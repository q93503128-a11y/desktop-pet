from __future__ import annotations

import os
import unittest
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication

from desktop_pet.character import load_character
from desktop_pet.manager_window import ManagerWindow, SoftSwitch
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
        self.assertEqual(self.window.minimumSize().width(), 880)
        self.assertEqual(self.window.minimumSize().height(), 580)
        for page in self.window.page_names():
            self.window.open_page(page)
            self.app.processEvents()
            self.assertEqual(self.window.current_page, page)
        self.assertFalse(self.window.import_button.isEnabled())
        self.assertFalse(self.window.export_button.isEnabled())
        self.assertFalse(self.window.autostart_edit.isEnabled())
        self.assertFalse(self.window.idle_edit.isEnabled())
        self.assertTrue(self.window.sleep_button.isEnabled())
        self.assertIsInstance(self.window.animation_enabled_edit, SoftSwitch)
        self.assertIsInstance(self.window.topmost_edit, SoftSwitch)

        self.window.resize(880, 580)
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

    def test_external_settings_change_preserves_draft_and_cancel_loads_latest(self) -> None:
        self.window.open_page("settings")
        self.window.speed_edit.setValue(1.5)
        changed = replace(self.snapshot, always_on_top=False, animation_speed=2.0)
        self.window.apply_snapshot(changed)
        self.assertEqual(self.window.speed_edit.value(), 1.5)
        self.assertIn("이 창 밖에서 설정이 바뀌었습니다", self.window.settings_feedback.text())
        self.window._reset_settings_draft()
        self.assertEqual(self.window.speed_edit.value(), 2.0)
        self.assertFalse(self.window.topmost_edit.isChecked())
        self.assertFalse(self.window._settings_external_change)

    def test_manager_reports_activation_and_deactivation(self) -> None:
        states: list[bool] = []
        self.window.activeStateChanged.connect(states.append)
        QApplication.sendEvent(self.window, QEvent(QEvent.Type.WindowActivate))
        QApplication.sendEvent(self.window, QEvent(QEvent.Type.WindowDeactivate))
        self.assertEqual(states[-2:], [True, False])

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

    def test_animation_preview_has_frame_thumbnails_and_highlights_playing_frame(self) -> None:
        self.window.open_page("animations")
        self.app.processEvents()
        clip = self.character.animations[self.window._animation_name]
        self.assertEqual(self.window.frame_list.count(), len(clip.frames))
        self.assertFalse(self.window.frame_list.item(0).icon().isNull())
        self.assertEqual(self.window.frame_list.verticalScrollBarPolicy(), Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.assertEqual(self.window.frame_list.currentRow(), 0)
        player = self.window._preview_player
        player.resume()
        player._timer.stop()
        player._advance()
        player._timer.stop()
        player.pause()
        self.app.processEvents()
        self.assertEqual(player.current_frame_index, 1)
        self.assertEqual(self.window.frame_list.currentRow(), 1)

    def test_library_grid_reflows_and_caps_card_width(self) -> None:
        fixtures = tuple(replace(self.character, id=f"fixture_{index}", name=f"Test Character {index}") for index in range(1, 5))
        snapshot = replace(self.snapshot, characters=(self.character, *fixtures))
        window = ManagerWindow(snapshot)
        try:
            window.resize(880, 580)
            window.show()
            window.open_page("pets")
            self.app.processEvents()
            window._relayout_library()
            self.assertEqual(len(window._library_cards), 5)
            self.assertGreaterEqual(window._library_columns, 2)
            self.assertTrue(all(card.width() <= 340 for card in window._library_cards))
            window.resize(1440, 850)
            self.app.processEvents()
            window._relayout_library()
            self.assertEqual(window._library_columns, 3)
        finally:
            window.shutdown()
            self.app.processEvents()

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
        self.assertTrue(any("포인터가 펫 위에 놓이면  →  호버" in item and "자동으로 반응" in item for item in items))
        self.assertTrue(any("펫을 클릭하면  →  클릭 반응" in item for item in items))
        self.assertIn("현재 캐릭터에 연결된 반응", self.window.behavior_note.text())

    def test_soft_switch_has_distinct_pressed_and_checked_render_states(self) -> None:
        switch = SoftSwitch("상태 토글")
        switch.resize(switch.sizeHint())
        switch.show()
        self.app.processEvents()
        normal = switch.grab().toImage()
        switch.setDown(True)
        pressed = switch.grab().toImage()
        switch.setDown(False)
        switch.setChecked(True)
        checked = switch.grab().toImage()
        self.assertNotEqual(normal, pressed)
        self.assertNotEqual(normal, checked)
        switch.close()


if __name__ == "__main__":
    unittest.main()
