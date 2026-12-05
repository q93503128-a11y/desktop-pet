from __future__ import annotations

import os
import unittest
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint
from PySide6.QtGui import QKeySequence
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication, QPushButton

from desktop_pet.character import load_character
from desktop_pet.manager_window import ManagerWindow
from desktop_pet.quick_menu import PetQuickMenu
from desktop_pet.state import AppSnapshot


class ManagerWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])
        root = Path(__file__).resolve().parents[1]
        cls.character = load_character(root / "assets" / "characters" / "orbit_mote" / "character.json")
        cls.snapshot = AppSnapshot(
            character=cls.character, characters=(cls.character,), pet_visible=True,
            controller_visible=True, always_on_top=True, sleeping=False, pet_width=168,
            animations_enabled=True, animation_speed=1.0, global_hotkey="Ctrl+Alt+P",
            current_animation="idle",
        )

    def setUp(self) -> None:
        self.window = ManagerWindow(self.snapshot)
        self.window.show()
        self.app.processEvents()

    def tearDown(self) -> None:
        self.window.shutdown()
        self.app.processEvents()

    def test_pages_are_navigable_and_unsupported_controls_are_disabled(self) -> None:
        self.assertEqual(self.window.page_names(), ("overview", "pets", "animations", "behavior", "settings"))
        self.assertEqual(self.window.minimumSize().width(), 930)
        self.assertEqual(self.window.minimumSize().height(), 620)
        for page in self.window.page_names():
            self.window.open_page(page)
            self.app.processEvents()
            self.assertEqual(self.window.current_page, page)
        self.assertFalse(self.window.import_button.isEnabled())
        self.assertFalse(self.window.export_button.isEnabled())
        self.assertFalse(self.window.autostart_edit.isEnabled())
        self.assertFalse(self.window.idle_edit.isEnabled())
        self.assertTrue(self.window.sleep_button.isEnabled())

        self.window.resize(930, 620)
        self.window.open_page("animations")
        self.app.processEvents()
        scroll = self.window.stack.widget(self.window.PAGES["animations"])
        self.assertGreater(scroll.verticalScrollBar().maximum(), 0)

    def test_settings_apply_emits_draft_values_and_cancel_restores_snapshot(self) -> None:
        spy = QSignalSpy(self.window.settingsApplyRequested)
        self.window.hotkey_edit.setKeySequence(QKeySequence("Ctrl+Alt+O"))
        self.window.speed_edit.setValue(1.5)
        self.window._apply_settings()
        self.assertEqual(spy.count(), 1)
        values = spy.at(0)[0]
        self.assertEqual(values["global_hotkey"], "Ctrl+Alt+O")
        self.assertEqual(values["animation_speed"], 1.5)
        self.window._reset_settings_draft()
        self.assertEqual(self.window.hotkey_edit.keySequence().toString(), "Ctrl+Alt+P")

    def test_preview_player_is_separate_and_pauses_when_leaving_page(self) -> None:
        self.window.open_page("animations")
        self.app.processEvents()
        self.assertIsNotNone(self.window._preview_player)
        self.assertTrue(self.window._preview_player.is_paused)
        self.window._toggle_preview()
        self.assertFalse(self.window._preview_player.is_paused)
        self.window.open_page("behavior")
        self.assertTrue(self.window._preview_player.is_paused)
        self.assertEqual(self.window.preview_play_button.text(), "미리보기 재생")
        self.window.open_page("animations")
        self.window._toggle_preview()
        self.window.close()
        self.assertTrue(self.window._preview_player.is_paused)
        self.assertEqual(self.window.preview_play_button.text(), "미리보기 재생")
        self.app.processEvents()
        self.assertFalse(self.window.isVisible())

    def test_quick_menu_reflects_snapshot_and_emits_visibility_request(self) -> None:
        menu = PetQuickMenu()
        spy = QSignalSpy(menu.petVisibilityRequested)
        menu.show_for(self.snapshot, QPoint(20, 20))
        action = next(action for action in menu.actions() if action.text() == "펫 숨기기")
        action.trigger()
        self.assertEqual(spy.count(), 1)
        self.assertFalse(spy.at(0)[0])
        menu.close()

    def test_animation_controls_are_disabled_when_character_has_no_clips(self) -> None:
        character = replace(self.character, animations={})
        snapshot = replace(self.snapshot, character=character, characters=(character,))
        window = ManagerWindow(snapshot)
        try:
            window.open_page("animations")
            self.assertEqual(window.animation_title.text(), "애니메이션 없음")
            self.assertFalse(window.preview_play_button.isEnabled())
            self.assertFalse(window.preview_stop_button.isEnabled())
        finally:
            window.shutdown()
            self.app.processEvents()

    def test_behavior_page_labels_live_and_unavailable_triggers(self) -> None:
        self.window.open_page("behavior")
        items = [self.window.trigger_list.item(i).text() for i in range(self.window.trigger_list.count())]
        self.assertTrue(any("포인터 진입  →  hover" in item and "실행 경로 연결" in item for item in items))
        future_labels = {"랜덤·확률 행동", "프로그램·키 반응", "행동 체인·우선순위"}
        future = [button for button in self.window.findChildren(QPushButton) if button.text() in future_labels]
        self.assertEqual(len(future), len(future_labels))
        self.assertTrue(all(not button.isEnabled() for button in future))


if __name__ == "__main__":
    unittest.main()
