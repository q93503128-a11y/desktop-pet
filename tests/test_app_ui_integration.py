from __future__ import annotations

import os
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QKeySequence

from desktop_pet import app as app_module
from desktop_pet.config import SettingsStore


class _Hotkey:
    def __init__(self, *_args) -> None:
        self.value = ""

    def change(self, value: str):
        self.value = value
        return True, ""

    def close(self) -> None:
        pass


class DesktopPetUIIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_manager_commands_update_runtime_and_persist_isolated_settings(self) -> None:
        with tempfile.TemporaryDirectory(prefix="desktoppet-ui-test-") as temp:
            path = Path(temp) / "settings.json"
            server_name = "DesktopPetTest-" + uuid.uuid4().hex
            with patch.object(app_module, "SettingsStore", lambda: SettingsStore(path)), \
                 patch.object(app_module, "GlobalHotkey", _Hotkey), \
                 patch.object(app_module, "instance_server_name", lambda: server_name):
                runtime = app_module.DesktopPet(self.app)
                try:
                    runtime.open_manager("overview")
                    self.assertTrue(runtime.manager.isVisible())
                    self.assertFalse(runtime.controller.isVisible())
                    self.assertFalse(runtime.snapshot().controller_visible)
                    self.assertTrue(runtime.snapshot().controller_temporarily_hidden)
                    self.assertIn("컨트롤러 잠시 숨김", runtime.manager.overview_status.text())
                    runtime.manager.setWindowState(Qt.WindowState.WindowMinimized)
                    QApplication.sendEvent(runtime.manager, QEvent(QEvent.Type.WindowStateChange))
                    self.assertTrue(runtime.controller.isVisible())
                    runtime.manager.setWindowState(Qt.WindowState.WindowNoState)
                    runtime._set_manager_active(True)
                    self.assertFalse(runtime.controller.isVisible())
                    runtime.manager.topmost_button.click()
                    self.assertFalse(runtime.settings["always_on_top"])
                    self.assertFalse(runtime.snapshot().always_on_top)
                    runtime.manager.topmost_button.click()
                    self.assertTrue(runtime.settings["always_on_top"])

                    runtime.manager.sleep_button.click()
                    self.assertTrue(runtime.snapshot().sleeping)
                    runtime.manager.sleep_button.click()
                    self.assertFalse(runtime.snapshot().sleeping)

                    runtime.manager.visibility_button.click()
                    self.assertFalse(runtime.pet.isVisible())
                    self.assertTrue(runtime.player.is_paused)
                    self.assertEqual(runtime.manager.visibility_button.text(), "펫 표시")
                    runtime.set_pet_visible(True)

                    runtime.manager.close()
                    self.app.processEvents()
                    self.assertTrue(runtime.controller.isVisible())
                    self.assertTrue(runtime.snapshot().controller_visible)
                    self.assertFalse(runtime.snapshot().controller_temporarily_hidden)
                    runtime.controller.set_expanded(True, animate=False)
                    runtime.controller.size_slider.setValue(210)
                    self.assertEqual(runtime.pet.width(), 210)
                    self.assertEqual(runtime.snapshot().pet_width, 210)
                    runtime.controller.hide_button.click()
                    self.assertFalse(runtime.controller.isVisible())
                    self.assertFalse(runtime.snapshot().controller_visible)
                    runtime.show_controller()
                    self.assertTrue(runtime.snapshot().controller_visible)

                    runtime.open_manager("settings")
                    self.assertFalse(runtime.controller.isVisible())
                    runtime.manager.animation_enabled_edit.setChecked(False)
                    runtime.manager.settings_apply.click()
                    self.assertFalse(runtime.settings["animations_enabled"])
                    self.assertTrue(runtime.player.is_paused)
                    self.assertIn("애니메이션 중지", runtime.manager.overview_status.text())
                    runtime.manager.animation_enabled_edit.setChecked(True)
                    runtime.manager.settings_apply.click()
                    self.assertTrue(runtime.settings["animations_enabled"])
                    self.assertFalse(runtime.player.is_paused)
                    self.assertIn("애니메이션 재생", runtime.manager.overview_status.text())

                    runtime.manager.hotkey_edit.setKeySequence(QKeySequence("Ctrl+Alt+O"))
                    runtime.manager.speed_edit.setValue(2.0)
                    runtime.hotkey.change = lambda _value: (False, "이미 사용 중")
                    runtime.manager.settings_apply.click()
                    self.assertEqual(runtime.settings["global_hotkey"], "Ctrl+Alt+P")
                    self.assertEqual(runtime.settings["animation_speed"], 1.0)
                    self.assertIn("기존 설정", runtime.manager.settings_feedback.text())
                    self.assertEqual(runtime.manager.hotkey_edit.keySequence().toString(), "Ctrl+Alt+P")

                    runtime.manager.speed_edit.setValue(1.75)
                    runtime.manager.settings_apply.click()
                    self.assertEqual(runtime.settings["animation_speed"], 1.75)
                    self.assertEqual(runtime.player.speed, 1.75)
                    runtime._save_settings()
                    persisted = SettingsStore(path).load()
                    self.assertEqual(persisted["animation_speed"], 1.75)
                    self.assertEqual(persisted["character_id"], runtime.character.id)
                finally:
                    runtime.shutdown()
                    self.app.processEvents()

    def test_manager_temporary_hide_never_rewrites_controller_user_preference(self) -> None:
        with tempfile.TemporaryDirectory(prefix="desktoppet-controller-visibility-") as temp:
            path = Path(temp) / "settings.json"
            server_name = "DesktopPetTest-" + uuid.uuid4().hex
            with patch.object(app_module, "SettingsStore", lambda: SettingsStore(path)), \
                 patch.object(app_module, "GlobalHotkey", _Hotkey), \
                 patch.object(app_module, "instance_server_name", lambda: server_name):
                runtime = app_module.DesktopPet(self.app)
                try:
                    runtime.toggle_controller_visibility()
                    self.assertFalse(runtime.snapshot().controller_visible)
                    self.assertFalse(runtime.controller.isVisible())
                    runtime.open_manager("overview")
                    self.assertFalse(runtime.controller.isVisible())
                    self.assertFalse(runtime.snapshot().controller_temporarily_hidden)
                    runtime.manager.close()
                    self.app.processEvents()
                    self.assertFalse(runtime.controller.isVisible())
                    runtime._save_settings()
                    self.assertFalse(SettingsStore(path).load()["controller_visible"])
                finally:
                    runtime.shutdown()
                    self.app.processEvents()

    def test_snapshot_refresh_keeps_hover_tooltip_and_updates_animation_text(self) -> None:
        with tempfile.TemporaryDirectory(prefix="desktoppet-tooltip-refresh-") as temp:
            path = Path(temp) / "settings.json"
            server_name = "DesktopPetTest-" + uuid.uuid4().hex
            with patch.object(app_module, "SettingsStore", lambda: SettingsStore(path)), \
                 patch.object(app_module, "GlobalHotkey", _Hotkey), \
                 patch.object(app_module, "instance_server_name", lambda: server_name):
                runtime = app_module.DesktopPet(self.app)
                try:
                    runtime.controller.set_expanded(True, animate=False)
                    runtime.show_controller()
                    button = runtime.controller.top_button
                    QTest.mouseMove(button, button.rect().center(), delay=10)
                    QTest.qWait(530)
                    self.assertTrue(runtime.controller._tooltip_popup.isVisible())
                    self.assertEqual(runtime.controller._tooltip_popup.text(), "항상 위 끄기")

                    runtime._refresh_surfaces()
                    self.app.processEvents()
                    self.assertTrue(runtime.controller._tooltip_popup.isVisible())
                    self.assertEqual(runtime.controller._tooltip_popup.text(), "항상 위 끄기")

                    sleep_button = runtime.controller.sleep_button
                    QTest.mouseMove(sleep_button, sleep_button.rect().center(), delay=10)
                    QTest.qWait(530)
                    self.assertEqual(runtime.controller._tooltip_popup.text(), "잠자기")
                    runtime.toggle_sleep()
                    self.app.processEvents()
                    self.assertTrue(runtime.controller._tooltip_popup.isVisible())
                    self.assertEqual(runtime.controller._tooltip_popup.text(), "깨우기")
                finally:
                    runtime.shutdown()
                    self.app.processEvents()


if __name__ == "__main__":
    unittest.main()
