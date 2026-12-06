from __future__ import annotations

import ctypes
import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QPoint, QTimer, Qt
from PySide6.QtGui import QAction, QColor, QIcon, QImage, QPainter, QPixmap
from PySide6.QtNetwork import QLocalServer
from PySide6.QtWidgets import (
    QApplication,
    QMenu,
    QMessageBox,
    QSystemTrayIcon,
)

from .animation import AnimationPlayer
from .character import Character, CharacterError, scan_characters
from .config import APP_DATA_DIR, SettingsStore
from .controller import FloatingController
from .identity import APP_NAME
from .manager_window import ManagerWindow
from .pet_window import PetWindow
from .platform_windows import (
    GlobalHotkey,
    close_instance_mutex,
    create_instance_mutex,
    forward_to_existing_instance,
    instance_server_name,
)
from .quick_menu import PetQuickMenu
from .state import AppSnapshot
from .ui_theme import configure_app_font

log = logging.getLogger(__name__)
APP_ROOT = Path(__file__).resolve().parents[1]
CHARACTER_DIR = APP_ROOT / "assets" / "characters"
APP_MUTEX_HANDLE: int | None = None


def compose_widget_capture(widgets: list[QImage]) -> QImage:
    frames = [frame for frame in widgets if not frame.isNull()]
    margin = 30
    gap = 20
    width = max(
        360,
        margin * 2 + sum(frame.width() for frame in frames) + gap * max(0, len(frames) - 1),
    )
    height = max(260, max((frame.height() for frame in frames), default=0) + margin * 2)
    image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(QColor("#eef1f6"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    x = margin
    for frame in frames:
        painter.drawImage(x, (height - frame.height()) // 2, frame)
        x += frame.width() + gap
    painter.end()
    return image


def configure_logging() -> None:
    APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    file_handler = RotatingFileHandler(
        APP_DATA_DIR / "app.log", maxBytes=1_048_576, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    root.addHandler(file_handler)
    if sys.stdout is not None:
        console = logging.StreamHandler(sys.stdout)
        console.setFormatter(formatter)
        root.addHandler(console)


def make_icon() -> QIcon:
    image = QPixmap(64, 64)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#80e2a8"))
    painter.drawEllipse(8, 8, 48, 48)
    painter.setBrush(QColor("#202a32"))
    painter.drawEllipse(20, 23, 7, 9)
    painter.drawEllipse(37, 23, 7, 9)
    painter.drawArc(23, 29, 18, 14, 200 * 16, 140 * 16)
    painter.end()
    return QIcon(image)


class DesktopPet:
    def __init__(self, app: QApplication) -> None:
        self.app = app
        self.app.setWindowIcon(make_icon())
        self.app.setQuitOnLastWindowClosed(False)
        self.app.setStyle("Fusion")
        configure_app_font(self.app)
        self.store = SettingsStore()
        self.settings = self.store.load()
        self._controller_user_visible = bool(self.settings["controller_visible"])
        self._manager_active = False
        self._shutting_down = False
        for message in self.store.errors:
            log.warning(message)

        self.characters, self.catalog_errors = scan_characters(CHARACTER_DIR)
        if not self.characters:
            raise CharacterError("사용할 수 있는 캐릭터가 없습니다. 캐릭터 폴더의 JSON과 프레임을 확인해 주세요.")
        for message in self.catalog_errors:
            log.warning("캐릭터를 건너뜁니다: %s", message)
        if self.settings["character_id"] not in self.characters:
            if self.settings["character_id"]:
                log.warning("선택한 캐릭터를 찾을 수 없어 기본 캐릭터를 사용합니다.")
            self.settings["character_id"] = next(iter(self.characters))
        self.character = self.characters[self.settings["character_id"]]

        self.player = AnimationPlayer(self.character)
        self.manager: ManagerWindow | None = None
        self.pet = PetWindow(bool(self.settings["always_on_top"]))
        self.pet.set_width(int(self.settings["pet_width"]), persist=False)
        self.pet.set_frame(self.player.current_frame) if self.player.current_frame else None
        self.pet.restore_position(self.settings["pet_x"], self.settings["pet_y"])
        self.player.frameChanged.connect(self.pet.set_frame)
        self.player.finished.connect(self._animation_finished)
        self.player.animationChanged.connect(lambda _name: self._refresh_surfaces())
        self.pet.triggerRequested.connect(self._on_trigger)
        self.pet.quickMenuRequested.connect(self._show_quick_menu)
        self.pet.positionChanged.connect(self._save_pet_position)
        self.pet.widthChanged.connect(self._save_pet_width)
        self.pet.showControllerRequested.connect(self.show_controller)
        self.pet.hideRequested.connect(lambda: self.set_pet_visible(False))
        self.pet.quitRequested.connect(self.app.quit)

        self.controller = FloatingController(
            expanded=bool(self.settings["controller_expanded"]),
            always_on_top=bool(self.settings["always_on_top"]),
        )
        self.controller.set_pet_width(self.pet.width())
        controller_fallback = QPoint(
            self.pet.x() - self.controller.width() - 24,
            self.pet.y(),
        )
        self.controller.restore_position(
            self.settings["controller_x"],
            self.settings["controller_y"],
            fallback=controller_fallback,
        )
        self.controller.togglePetRequested.connect(self.toggle_pet_visibility)
        self.controller.sizeRequested.connect(self._set_pet_width)
        self.controller.alwaysOnTopRequested.connect(self._set_always_on_top)
        self.controller.settingsRequested.connect(self.open_settings)
        self.controller.sleepRequested.connect(self.toggle_sleep)
        self.controller.hideRequested.connect(self.toggle_controller_visibility)
        self.controller.set_sleep_available("sleep" in self.character.triggers and "wake" in self.character.triggers)
        self.controller.quitRequested.connect(self.app.quit)
        self.controller.positionChanged.connect(self._save_controller_position)
        self.controller.expandedChanged.connect(self._save_controller_expanded)

        self.quick_menu = PetQuickMenu(self.pet)
        self.quick_menu.petVisibilityRequested.connect(self.set_pet_visible)
        self.quick_menu.sleepRequested.connect(self.toggle_sleep)
        self.quick_menu.sizeRequested.connect(self._set_pet_width)
        self.quick_menu.animationsRequested.connect(self._set_animations_enabled)
        self.quick_menu.alwaysOnTopRequested.connect(self._set_always_on_top)
        self.quick_menu.settingsRequested.connect(self.open_settings)
        self.quick_menu.controllerRequested.connect(self.toggle_controller_visibility)
        self.quick_menu.characterRequested.connect(self._select_character)
        self.quick_menu.quitRequested.connect(self.app.quit)

        self.tray = QSystemTrayIcon(make_icon(), self.app)
        self.tray.setToolTip(APP_NAME)
        self.tray_menu = QMenu()
        self.pet_action = QAction(self.tray_menu)
        self.pet_action.triggered.connect(self.toggle_pet_visibility)
        self.tray_menu.addAction(self.pet_action)
        self.controller_action = QAction(self.tray_menu)
        self.controller_action.triggered.connect(self.toggle_controller_visibility)
        self.tray_menu.addAction(self.controller_action)
        self.tray_menu.addSeparator()
        settings_action = self.tray_menu.addAction("설정")
        settings_action.triggered.connect(self.open_settings)
        self.tray_menu.addSeparator()
        quit_action = self.tray_menu.addAction("프로그램 종료")
        quit_action.triggered.connect(self.app.quit)
        self.tray.setContextMenu(self.tray_menu)
        self.tray.activated.connect(self._tray_activated)
        self._update_tray_text()
        self.tray.show()
        if not QSystemTrayIcon.isSystemTrayAvailable():
            log.warning("Windows 알림 영역을 사용할 수 없어 트레이 메뉴가 동작하지 않을 수 있습니다.")

        self.hotkey = GlobalHotkey(self.toggle_pet_visibility, self.app)
        ok, detail = self.hotkey.change(self.settings["global_hotkey"])
        if not ok:
            log.warning("전역 단축키를 사용할 수 없습니다: %s", detail)
        self.server = QLocalServer(self.app)
        self.server_name = instance_server_name()
        QLocalServer.removeServer(self.server_name)
        self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        if not self.server.listen(self.server_name):
            log.warning("중복 실행 알림 서버를 열지 못했습니다: %s", self.server.errorString())
        self.server.newConnection.connect(self._accept_instance_request)

        self._save_timer = QTimer(self.app)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(450)
        self._save_timer.timeout.connect(self._save_settings)

        self._connect_screen_events()
        self.player.set_speed(float(self.settings["animation_speed"]))
        if not self.settings["animations_enabled"] or not self.settings["pet_visible"]:
            self.player.pause()
        self.player.play(self.character.default_animation, priority=0, force=True)
        if self.settings["animations_enabled"] and self.settings["pet_visible"]:
            self.player.resume()

        if self.settings["pet_visible"]:
            self.pet.show()
        if self._controller_user_visible:
            self.controller.show()
        if self.catalog_errors or self.store.errors:
            QTimer.singleShot(900, self._show_recovery_notice)
        log.info(
            "시작: 캐릭터=%s, 플랫폼=%s, HWND=%s/%s, DPI 논리 좌표=%s, 펫 표시=%s, 컨트롤러 표시=%s",
            self.character.id,
            self.app.platformName(),
            int(self.pet.winId()),
            int(self.controller.winId()),
            [screen.geometry().getRect() for screen in self.app.screens()],
            self.pet.isVisible(),
            self.controller.isVisible(),
        )

    def _connect_screen_events(self) -> None:
        gui = self.app
        gui.screenAdded.connect(self._screen_added)
        gui.screenRemoved.connect(lambda _screen: QTimer.singleShot(0, self._clamp_windows))
        for screen in gui.screens():
            screen.geometryChanged.connect(lambda _rect: QTimer.singleShot(0, self._clamp_windows))

    def _screen_added(self, screen) -> None:
        screen.geometryChanged.connect(lambda _rect: QTimer.singleShot(0, self._clamp_windows))
        self._clamp_windows()

    def _clamp_windows(self) -> None:
        if self.pet:
            from .geometry import clamp_visible

            self.pet.setGeometry(clamp_visible(self.pet.geometry()))
        if self.controller:
            from .geometry import clamp_visible

            self.controller.setGeometry(clamp_visible(self.controller.geometry()))

    def _show_recovery_notice(self) -> None:
        details = []
        details.extend(self.store.errors)
        if self.catalog_errors:
            details.append(f"문제가 있는 캐릭터 {len(self.catalog_errors)}개를 건너뛰었습니다.")
        if details:
            self.tray.showMessage(
                APP_NAME,
                "\n".join(details)[:600],
                QSystemTrayIcon.MessageIcon.Warning,
                6000,
            )

    def _save_pet_position(self, x: int, y: int) -> None:
        self.settings["pet_x"], self.settings["pet_y"] = x, y
        self._schedule_save()

    def _save_pet_width(self, width: int) -> None:
        self.settings["pet_width"] = width
        self.controller.set_pet_width(width)
        self._schedule_save()

    def _save_controller_position(self, x: int, y: int) -> None:
        self.settings["controller_x"], self.settings["controller_y"] = x, y
        self._schedule_save()

    def _save_controller_expanded(self, expanded: bool) -> None:
        self.settings["controller_expanded"] = expanded
        self._schedule_save()

    def _schedule_save(self) -> None:
        self._save_timer.start()

    def _save_settings(self) -> None:
        self.settings["pet_visible"] = self.pet.isVisible()
        self.settings["controller_visible"] = self._controller_user_visible
        self.settings["always_on_top"] = bool(self.pet.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
        self.settings["controller_expanded"] = self.controller.is_expanded
        try:
            self.store.save(self.settings)
        except OSError:
            log.exception("설정을 저장하지 못했습니다.")

    def set_pet_visible(self, visible: bool) -> None:
        if visible:
            self.pet.show()
            self.pet.raise_()
            if self.settings["animations_enabled"]:
                self.player.resume()
        else:
            self.pet.hide()
            self.player.pause()
        self._refresh_surfaces()
        self._schedule_save()

    def toggle_pet_visibility(self) -> None:
        self.set_pet_visible(not self.pet.isVisible())

    def show_controller(self) -> None:
        self._controller_user_visible = True
        self.settings["controller_visible"] = True
        self._apply_controller_visibility()
        self._refresh_surfaces()
        self._schedule_save()

    def toggle_controller_visibility(self) -> None:
        self._controller_user_visible = not self._controller_user_visible
        self.settings["controller_visible"] = self._controller_user_visible
        self._apply_controller_visibility()
        self._refresh_surfaces()
        self._schedule_save()

    def _apply_controller_visibility(self) -> None:
        should_show = self._controller_user_visible and not self._manager_active and not self._shutting_down
        if should_show and not self.controller.isVisible():
            self.controller.show()
            self.controller.raise_()
        elif not should_show and self.controller.isVisible():
            self.controller.hide()

    def _set_manager_active(self, active: bool) -> None:
        active = bool(active)
        if self._manager_active == active:
            return
        self._manager_active = active
        self._apply_controller_visibility()
        self._refresh_surfaces()

    def _update_tray_text(self) -> None:
        self.pet_action.setText("펫 숨기기" if self.pet.isVisible() else "펫 표시")
        self.controller_action.setText(
            "컨트롤러 숨기기" if self._controller_user_visible else "컨트롤러 표시"
        )
        if self.controller:
            self.controller.set_pet_visible(self.pet.isVisible())

    def snapshot(self) -> AppSnapshot:
        return AppSnapshot(
            character=self.character,
            characters=tuple(sorted(self.characters.values(), key=lambda item: item.name.casefold())),
            pet_visible=self.pet.isVisible(),
            controller_visible=self.controller.isVisible(),
            always_on_top=bool(self.pet.windowFlags() & Qt.WindowType.WindowStaysOnTopHint),
            sleeping=self._is_sleeping(),
            pet_width=self.pet.width(),
            animations_enabled=bool(self.settings["animations_enabled"]),
            animation_speed=float(self.settings["animation_speed"]),
            global_hotkey=str(self.settings["global_hotkey"]),
            current_animation=self.player.current_name or "",
            controller_temporarily_hidden=self._controller_user_visible and self._manager_active,
        )

    def _refresh_surfaces(self) -> None:
        if not hasattr(self, "controller") or not hasattr(self, "pet"):
            return
        state = self.snapshot()
        self.controller.set_character_name(state.character.name)
        self.controller.set_pet_visible(state.pet_visible)
        self.controller.set_pet_width(state.pet_width)
        self.controller.set_always_on_top(state.always_on_top)
        self.controller.set_sleep_available("sleep" in state.character.triggers and "wake" in state.character.triggers)
        self.controller.set_sleeping(state.sleeping)
        self._update_tray_text()
        if self.manager is not None:
            self.manager.apply_snapshot(state)

    def _show_quick_menu(self, x: int, y: int) -> None:
        self.quick_menu.show_for(self.snapshot(), QPoint(x, y))

    def _set_animations_enabled(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if self.settings["animations_enabled"] == enabled:
            return
        self.settings["animations_enabled"] = enabled
        if enabled and self.pet.isVisible():
            self.player.resume()
        else:
            self.player.pause()
        self._schedule_save()
        self._refresh_surfaces()

    def _tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.toggle_pet_visibility()

    def _set_pet_width(self, width: int) -> None:
        self.pet.set_width(width)

    def _set_always_on_top(self, enabled: bool) -> None:
        self.settings["always_on_top"] = enabled
        self.pet.apply_always_on_top(enabled)
        self.controller.set_always_on_top(enabled)
        self._schedule_save()
        self._refresh_surfaces()

    def _on_trigger(self, event_name: str) -> None:
        if not self.settings["animations_enabled"]:
            return
        sleeping = self._is_sleeping()
        if sleeping and event_name not in ("click", "wake"):
            return
        trigger = self.character.triggers.get(event_name)
        if trigger is None:
            return
        context = {
            "character_id": self.character.id,
            "pet_visible": self.pet.isVisible(),
            "controller_visible": self.controller.isVisible(),
            "cursor_over": self.pet.underMouse(),
            "is_sleeping": sleeping,
            "always_on_top": bool(self.pet.windowFlags() & Qt.WindowType.WindowStaysOnTopHint),
        }
        if any(context.get(key, object()) != value for key, value in trigger.when.items()):
            return
        if self.player.current_name == trigger.animation and event_name != "click":
            return
        try:
            self.player.play(
                trigger.animation,
                priority=trigger.priority,
                speed=float(self.settings["animation_speed"]),
                force=event_name in ("click", "wake"),
            )
        except (KeyError, CharacterError):
            log.exception("애니메이션 전환에 실패했습니다: %s", event_name)

    def _animation_finished(self, name: str) -> None:
        clip = self.character.animations.get(name)
        if clip and clip.mode == "once":
            fallback = "mouse_enter" if self.pet.underMouse() else "mouse_leave"
            self._on_trigger(fallback)

    def toggle_sleep(self) -> None:
        sleep_trigger = self.character.triggers.get("sleep")
        wake_trigger = self.character.triggers.get("wake")
        if sleep_trigger is None or wake_trigger is None:
            self.controller.set_sleep_available(False)
            return
        if self._is_sleeping():
            self._on_trigger("wake")
            self.controller.set_sleeping(False)
        else:
            self._on_trigger("sleep")
            self.controller.set_sleeping(self._is_sleeping())
        self._refresh_surfaces()

    def _is_sleeping(self) -> bool:
        sleep_trigger = self.character.triggers.get("sleep")
        return bool(sleep_trigger and self.player.current_name == sleep_trigger.animation)

    def open_manager(self, page: str = "overview") -> None:
        if self.manager is None:
            self.manager = ManagerWindow(self.snapshot())
            self.manager.activeStateChanged.connect(self._set_manager_active)
            self.manager.petVisibilityRequested.connect(self.set_pet_visible)
            self.manager.sleepRequested.connect(self.toggle_sleep)
            self.manager.sizeRequested.connect(self._set_pet_width)
            self.manager.alwaysOnTopRequested.connect(self._set_always_on_top)
            self.manager.animationsRequested.connect(self._set_animations_enabled)
            self.manager.settingsApplyRequested.connect(self._apply_manager_settings)
            self.manager.characterRequested.connect(self._select_character)
            self.manager.quitRequested.connect(self.app.quit)
        else:
            self.manager.apply_snapshot(self.snapshot(), reset_settings=True)
        self._set_manager_active(True)
        self.manager.open_page(page)
        self.manager.show()
        self.manager.raise_()
        self.manager.activateWindow()

    def open_settings(self) -> None:
        self.open_manager("settings")

    def _apply_manager_settings(self, values: dict) -> None:
        new_hotkey = str(values.get("global_hotkey", self.settings["global_hotkey"]))[:64]
        if not new_hotkey:
            new_hotkey = str(self.settings["global_hotkey"])
        if new_hotkey != self.settings["global_hotkey"]:
            ok, detail = self.hotkey.change(new_hotkey)
            if not ok:
                if self.manager:
                    self.manager.apply_snapshot(self.snapshot(), reset_settings=True)
                    self.manager.show_error(f"단축키를 등록하지 못했습니다. 기존 설정을 유지했습니다.\n{detail}")
                return
        try:
            speed = max(0.1, min(4.0, float(values.get("animation_speed", self.settings["animation_speed"]))))
        except (TypeError, ValueError):
            speed = float(self.settings["animation_speed"])
        animations_enabled = bool(values.get("animations_enabled", self.settings["animations_enabled"]))
        always_on_top = bool(values.get("always_on_top", self.settings["always_on_top"]))
        self.settings["global_hotkey"] = new_hotkey
        self.settings["animation_speed"] = speed
        self.settings["animations_enabled"] = animations_enabled
        self.player.set_speed(speed)
        if animations_enabled and self.pet.isVisible():
            self.player.resume()
        else:
            self.player.pause()
        if always_on_top != bool(self.settings["always_on_top"]):
            self._set_always_on_top(always_on_top)
        else:
            self.settings["always_on_top"] = always_on_top
            self._schedule_save()
        self._refresh_surfaces()
        if self.manager:
            self.manager.apply_snapshot(self.snapshot(), reset_settings=True)
            self.manager.settings_feedback.setStyleSheet("color: #4E9579; font-size: 11px;")
            self.manager.settings_feedback.setText("설정을 적용했습니다.")

    def _select_character(self, character_id: str) -> None:
        if character_id not in self.characters:
            return
        self.settings["character_id"] = character_id
        character = self.characters[character_id]
        if character.id == self.character.id:
            self._schedule_save()
            self._refresh_surfaces()
            return
        self.player.pause()
        self.player.deleteLater()
        self.character = character
        self.player = AnimationPlayer(character, self.app)
        self.player.frameChanged.connect(self.pet.set_frame)
        self.player.finished.connect(self._animation_finished)
        self.player.animationChanged.connect(lambda _name: self._refresh_surfaces())
        self.player.set_speed(float(self.settings["animation_speed"]))
        self.player.play(character.default_animation, priority=0, force=True)
        self.pet.set_width(character.default_size)
        self.controller.set_sleep_available("sleep" in character.triggers and "wake" in character.triggers)
        self.controller.set_sleeping(False)
        if not self.settings["animations_enabled"] or not self.pet.isVisible():
            self.player.pause()
        self._refresh_surfaces()
        self._schedule_save()

    def _accept_instance_request(self) -> None:
        while self.server.hasPendingConnections():
            socket = self.server.nextPendingConnection()
            socket.readyRead.connect(lambda s=socket: self._read_instance_command(s))
            QTimer.singleShot(0, lambda s=socket: self._read_instance_command(s))

    def _read_instance_command(self, socket) -> None:
        payload = bytes(socket.readAll()).decode("utf-8", errors="replace").strip()
        if not payload:
            return
        if payload == "show":
            self.set_pet_visible(True)
            self.show_controller()
        elif payload == "toggle":
            self.toggle_pet_visibility()
        elif payload == "toggle-controller":
            self.toggle_controller_visibility()
        elif payload == "sleep":
            self.toggle_sleep()
        elif payload == "capture":
            self.capture_live_widgets()
        elif payload == "settings":
            QTimer.singleShot(0, self.open_settings)
        elif payload == "status":
            log.info(
                "상태: pet-visible=%s controller-visible=%s always-on-top=%s hwnd=%s/%s pos=%s/%s size=%s/%s animation=%s paused=%s speed=%.2f tray=%s",
                self.pet.isVisible(),
                self.controller.isVisible(),
                bool(self.pet.windowFlags() & Qt.WindowType.WindowStaysOnTopHint),
                int(self.pet.winId()),
                int(self.controller.winId()),
                self.pet.pos().toTuple(),
                self.controller.pos().toTuple(),
                self.pet.size().toTuple(),
                self.controller.size().toTuple(),
                self.player.current_name,
                self.player.is_paused,
                float(self.settings["animation_speed"]),
                self.tray.isVisible(),
            )
        elif payload == "quit":
            self.app.quit()
        socket.disconnectFromServer()

    def capture_live_widgets(self) -> Path:
        output = APP_ROOT / "artifacts" / "latest.png"
        output.parent.mkdir(parents=True, exist_ok=True)
        widgets: list[QImage] = []
        if self.pet.isVisible():
            pet = self.pet.grab().toImage()
            if pet.isNull():
                raise RuntimeError("펫 창 캡처를 만들지 못했습니다.")
            scale = min(1.0, 250.0 / max(1, pet.height()), 510.0 / max(1, pet.width()))
            widgets.append(
                pet.scaled(
                    round(pet.width() * scale),
                    round(pet.height() * scale),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        if self.controller.isVisible():
            controller = self.controller.grab().toImage()
            if controller.isNull():
                raise RuntimeError("컨트롤러 캡처를 만들지 못했습니다.")
            widgets.append(controller)
        image = compose_widget_capture(widgets)
        if not image.save(str(output), "PNG"):
            raise OSError(f"화면 캡처를 저장하지 못했습니다: {output}")
        log.info(
            "실행 화면 캡처: %s (%dx%d, 표시 창 %d개)",
            output,
            image.width(),
            image.height(),
            len(widgets),
        )
        return output

    def shutdown(self) -> None:
        self._shutting_down = True
        self._save_timer.stop()
        self._save_settings()
        self.hotkey.close()
        self.tray.hide()
        self.server.close()
        self.quick_menu.close()
        if self.manager:
            self.manager.shutdown()
            self.manager = None
        self.pet.close()
        self.controller.close()
        log.info("정상 종료")


def main() -> int:
    global APP_MUTEX_HANDLE
    configure_logging()
    QCoreApplication.setOrganizationName("MoonLab")
    QCoreApplication.setApplicationName(APP_NAME)
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationDisplayName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)

    try:
        APP_MUTEX_HANDLE, owns_mutex = create_instance_mutex()
    except OSError:
        log.exception("단일 실행 잠금을 만들지 못했습니다.")
        return 2
    server_name = instance_server_name()
    if not owns_mutex:
        commands = {
            "--capture": "capture",
            "--settings": "settings",
            "--status": "status",
            "--toggle": "toggle",
            "--toggle-controller": "toggle-controller",
            "--sleep": "sleep",
            "--quit": "quit",
        }
        command = next((value for key, value in commands.items() if key in sys.argv[1:]), "show")
        forwarded = forward_to_existing_instance(server_name, command=command)
        if APP_MUTEX_HANDLE:
            close_instance_mutex(APP_MUTEX_HANDLE)
            APP_MUTEX_HANDLE = None
        return 0 if forwarded else 3

    try:
        runtime = DesktopPet(app)
    except Exception as exc:
        log.exception("프로그램을 시작하지 못했습니다.")
        QMessageBox.critical(None, f"{APP_NAME} 시작 오류", str(exc))
        if APP_MUTEX_HANDLE:
            close_instance_mutex(APP_MUTEX_HANDLE)
            APP_MUTEX_HANDLE = None
        return 1
    app.aboutToQuit.connect(runtime.shutdown)
    if "--settings" in sys.argv[1:]:
        QTimer.singleShot(0, runtime.open_settings)
    if "--capture" in sys.argv[1:]:
        runtime.set_pet_visible(True)
        runtime.show_controller()
        QTimer.singleShot(800, lambda: (runtime.capture_live_widgets(), app.quit()))
    result = app.exec()
    if APP_MUTEX_HANDLE:
        close_instance_mutex(APP_MUTEX_HANDLE)
        APP_MUTEX_HANDLE = None
    return result


if __name__ == "__main__":
    raise SystemExit(main())
