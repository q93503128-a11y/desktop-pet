from __future__ import annotations

from PySide6.QtCore import QPoint, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu

from .state import AppSnapshot
from .ui_theme import icon


class PetQuickMenu(QMenu):
    petVisibilityRequested = Signal(bool)
    sleepRequested = Signal()
    sizeRequested = Signal(int)
    animationsRequested = Signal(bool)
    alwaysOnTopRequested = Signal(bool)
    settingsRequested = Signal()
    controllerRequested = Signal()
    characterRequested = Signal(str)
    quitRequested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("PetQuickMenu")
        self.setStyleSheet(
            "QMenu { background-color: rgba(255,254,255,248); border: 1px solid #E8E3EE; "
            "border-radius: 15px; padding: 7px; color: #514A62; }"
            "QMenu::item { padding: 9px 30px 9px 14px; border-radius: 9px; }"
            "QMenu::item:selected { color: #6D588F; background-color: #F0EBF8; }"
            "QMenu::item:disabled { color: #AAA4B4; }"
            "QMenu::separator { height: 1px; margin: 5px 9px; background-color: #EEEAF2; }"
        )
        self.setMinimumWidth(238)

    def show_for(self, snapshot: AppSnapshot, position: QPoint) -> None:
        self.clear()
        visibility_label = "펫 숨기기" if snapshot.pet_visible else "펫 표시"
        visibility_icon = "eye-off" if snapshot.pet_visible else "eye"
        self._action(visibility_label, visibility_icon, lambda: self.petVisibilityRequested.emit(not snapshot.pet_visible))

        sleep_action = self._action(
            "깨우기" if snapshot.sleeping else "잠자기",
            "sun" if snapshot.sleeping else "moon",
            self.sleepRequested.emit,
        )
        can_sleep = "sleep" in snapshot.character.triggers and "wake" in snapshot.character.triggers
        sleep_action.setEnabled(can_sleep)
        if not can_sleep:
            sleep_action.setToolTip("이 캐릭터에는 sleep/wake 트리거가 없습니다")

        size_menu = self.addMenu("크기 프리셋")
        for label, size in (("작게 · 112", 112), ("기본 · 168", 168), ("크게 · 240", 240)):
            action = QAction(label, size_menu)
            action.setCheckable(True)
            action.setChecked(snapshot.pet_width == size)
            action.triggered.connect(lambda _checked=False, value=size: self.sizeRequested.emit(value))
            size_menu.addAction(action)

        animations = QAction(icon("play" if snapshot.animations_enabled else "pause"), "애니메이션 재생", self)
        animations.setCheckable(True)
        animations.setChecked(snapshot.animations_enabled)
        animations.toggled.connect(self.animationsRequested.emit)
        self.addAction(animations)

        topmost = QAction(icon("app-window"), "항상 위에 표시", self)
        topmost.setCheckable(True)
        topmost.setChecked(snapshot.always_on_top)
        topmost.toggled.connect(self.alwaysOnTopRequested.emit)
        self.addAction(topmost)

        characters = self.addMenu("캐릭터 전환")
        for character in snapshot.characters:
            action = QAction(character.name, characters)
            action.setCheckable(True)
            action.setChecked(character.id == snapshot.character.id)
            action.setToolTip(character.author or character.id)
            action.triggered.connect(lambda _checked=False, character_id=character.id: self.characterRequested.emit(character_id))
            characters.addAction(action)

        self.addSeparator()
        self._action("관리 창 열기", "settings-2", self.settingsRequested.emit)
        self._action(
            "컨트롤러 숨기기" if snapshot.controller_visible else "컨트롤러 표시",
            "eye-off" if snapshot.controller_visible else "eye",
            self.controllerRequested.emit,
        )
        self.addSeparator()
        self._action("프로그램 종료", "power", self.quitRequested.emit)
        self.popup(position)

    def _action(self, label: str, icon_name: str, callback) -> QAction:
        action = QAction(icon(icon_name), label, self)
        action.triggered.connect(callback)
        self.addAction(action)
        return action
