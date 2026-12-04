from __future__ import annotations

import ctypes
import hashlib
import logging
import os
import time
import getpass
from ctypes import wintypes
from dataclasses import dataclass
from typing import Callable

from PySide6.QtCore import QAbstractNativeEventFilter, Qt
from PySide6.QtGui import QKeySequence

from .identity import APP_NAME

log = logging.getLogger(__name__)

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
ERROR_HOTKEY_ALREADY_REGISTERED = 1409


@dataclass(frozen=True)
class HotkeySpec:
    modifiers: int
    virtual_key: int
    portable_text: str


def parse_hotkey(text: str) -> HotkeySpec:
    sequence = QKeySequence(text)
    if sequence.count() != 1:
        raise ValueError("단축키 하나만 지정해 주세요.")
    combo = sequence[0]
    key = int(combo.key())
    qt_modifiers = combo.keyboardModifiers()
    modifiers = MOD_NOREPEAT
    if qt_modifiers & Qt.KeyboardModifier.ControlModifier:
        modifiers |= MOD_CONTROL
    if qt_modifiers & Qt.KeyboardModifier.AltModifier:
        modifiers |= MOD_ALT
    if qt_modifiers & Qt.KeyboardModifier.ShiftModifier:
        modifiers |= MOD_SHIFT
    if qt_modifiers & Qt.KeyboardModifier.MetaModifier:
        raise ValueError("Windows 키 조합은 예약 충돌을 피하기 위해 사용할 수 없습니다.")
    if not modifiers & (MOD_CONTROL | MOD_ALT | MOD_SHIFT):
        raise ValueError("Ctrl, Alt 또는 Shift를 포함해 주세요.")
    if 0x30 <= key <= 0x39 or 0x41 <= key <= 0x5A:
        virtual_key = key
    elif 0x01000030 <= key <= 0x01000047:
        virtual_key = 0x70 + (key - 0x01000030)
    elif key == int(Qt.Key.Key_Space):
        virtual_key = 0x20
    else:
        raise ValueError("단축키는 문자, 숫자, F1~F11 또는 F13~F24만 지원합니다.")
    if virtual_key == 0x7B:
        raise ValueError("F12는 Windows 디버거 예약 키입니다.")
    if virtual_key in range(0x70, 0x7C) and virtual_key != 0x7B:
        pass
    return HotkeySpec(modifiers, virtual_key, sequence.toString(QKeySequence.SequenceFormat.PortableText))


class GlobalHotkey(QAbstractNativeEventFilter):
    """User-level Win32 RegisterHotKey wrapper with conflict-safe replacement."""

    def __init__(self, callback: Callable[[], None], app) -> None:
        super().__init__()
        self.callback = callback
        self.app = app
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.user32.RegisterHotKey.argtypes = (wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT)
        self.user32.RegisterHotKey.restype = wintypes.BOOL
        self.user32.UnregisterHotKey.argtypes = (wintypes.HWND, ctypes.c_int)
        self.user32.UnregisterHotKey.restype = wintypes.BOOL
        self.active_id: int | None = None
        self.active_spec: HotkeySpec | None = None
        self._next_id = 0xD351
        app.installNativeEventFilter(self)

    def change(self, text: str) -> tuple[bool, str]:
        try:
            spec = parse_hotkey(text)
        except ValueError as exc:
            return False, str(exc)
        if self.active_spec == spec:
            return True, spec.portable_text
        new_id = self._next_id
        self._next_id += 1
        if not self.user32.RegisterHotKey(None, new_id, spec.modifiers, spec.virtual_key):
            error = ctypes.get_last_error()
            if error == ERROR_HOTKEY_ALREADY_REGISTERED:
                return False, "다른 프로그램이 이미 사용 중인 단축키입니다."
            return False, f"단축키를 등록하지 못했습니다 (Windows 오류 {error})."
        old_id = self.active_id
        self.active_id = new_id
        self.active_spec = spec
        if old_id is not None:
            self.user32.UnregisterHotKey(None, old_id)
        log.info("전역 단축키 등록: %s", spec.portable_text)
        return True, spec.portable_text

    def nativeEventFilter(self, event_type, message):
        if self.active_id is None or b"windows_generic_MSG" not in bytes(event_type):
            return False, 0
        try:
            msg = ctypes.cast(int(message), ctypes.POINTER(wintypes.MSG)).contents
        except (TypeError, ValueError, ctypes.ArgumentError):
            return False, 0
        if msg.message == WM_HOTKEY and msg.wParam == self.active_id:
            self.callback()
            return True, 0
        return False, 0

    def close(self) -> None:
        self.app.removeNativeEventFilter(self)
        if self.active_id is not None:
            self.user32.UnregisterHotKey(None, self.active_id)
            self.active_id = None
            self.active_spec = None


def create_instance_mutex() -> tuple[int, bool]:
    """Returns a handle to a per-user, per-session mutex and whether this process owns first start."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    profile = os.environ.get("USERPROFILE", os.path.expanduser("~")).casefold()
    user = getpass.getuser().casefold()
    suffix = hashlib.sha256(f"{user}|{profile}".encode("utf-8")).hexdigest()[:16]
    name = f"Local\\{APP_NAME}-{suffix}"
    handle = kernel32.CreateMutexW(None, False, name)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    already_exists = ctypes.get_last_error() == 183
    return int(handle), not already_exists


def instance_server_name() -> str:
    profile = os.environ.get("USERPROFILE", os.path.expanduser("~")).casefold()
    user = getpass.getuser().casefold()
    suffix = hashlib.sha256(f"{user}|{profile}".encode("utf-8")).hexdigest()[:16]
    return f"{APP_NAME}-{suffix}"


def close_instance_mutex(handle: int) -> None:
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel32.CloseHandle.restype = wintypes.BOOL
    kernel32.CloseHandle(wintypes.HANDLE(handle))


def forward_to_existing_instance(
    server_name: str, timeout_ms: int = 1200, command: str = "show"
) -> bool:
    from PySide6.QtNetwork import QLocalSocket

    deadline = time.monotonic() + timeout_ms / 1000
    while time.monotonic() < deadline:
        socket = QLocalSocket()
        socket.connectToServer(server_name)
        if socket.waitForConnected(120):
            socket.write((command + "\n").encode("utf-8"))
            socket.flush()
            socket.waitForBytesWritten(300)
            socket.disconnectFromServer()
            return True
        time.sleep(0.05)
    log.error("기존 프로그램을 깨우지 못했습니다. 로컬 메시지 서버에 연결할 수 없습니다.")
    return False
