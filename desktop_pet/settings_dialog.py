from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QVBoxLayout,
    QKeySequenceEdit,
)

from .character import Character
from .identity import APP_NAME


class SettingsDialog(QDialog):
    def __init__(self, characters: dict[str, Character], current: dict, parent=None) -> None:
        super().__init__(parent, Qt.WindowType.Dialog)
        self.setWindowTitle(f"{APP_NAME} 설정")
        self.setMinimumWidth(340)
        root = QVBoxLayout(self)
        form = QFormLayout()
        self.character = QComboBox()
        for character_id, character in characters.items():
            self.character.addItem(character.name, character_id)
        index = self.character.findData(current.get("character_id"))
        if index >= 0:
            self.character.setCurrentIndex(index)
        form.addRow("캐릭터", self.character)

        self.hotkey = QKeySequenceEdit(QKeySequence(current.get("global_hotkey", "Ctrl+Alt+P")))
        self.hotkey.setMaximumSequenceLength(1)
        self.hotkey.setToolTip("전역 단축키. 다른 프로그램이 사용 중인 키는 등록되지 않습니다.")
        form.addRow("표시 단축키", self.hotkey)

        self.speed = QDoubleSpinBox()
        self.speed.setRange(0.25, 3.0)
        self.speed.setSingleStep(0.25)
        self.speed.setValue(float(current.get("animation_speed", 1.0)))
        self.speed.setSuffix("×")
        form.addRow("애니메이션 속도", self.speed)

        self.animations = QCheckBox("애니메이션 재생")
        self.animations.setChecked(bool(current.get("animations_enabled", True)))
        form.addRow("", self.animations)
        root.addLayout(form)
        note = QLabel("단축키는 다른 프로그램과 겹치면 저장되지 않습니다.")
        note.setStyleSheet("color: #6c7482; font-size: 11px;")
        root.addWidget(note)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def values(self) -> dict:
        return {
            "character_id": self.character.currentData(),
            "global_hotkey": self.hotkey.keySequence().toString(QKeySequence.SequenceFormat.PortableText),
            "animation_speed": self.speed.value(),
            "animations_enabled": self.animations.isChecked(),
        }
