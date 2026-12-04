from __future__ import annotations

import os
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from desktop_pet.platform_windows import GlobalHotkey, parse_hotkey


class HotkeyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_default_hotkey_maps_to_native_letter(self) -> None:
        hotkey = parse_hotkey("Ctrl+Alt+P")
        self.assertEqual(hotkey.virtual_key, ord("P"))
        self.assertIn("Ctrl", hotkey.portable_text)
        self.assertIn("Alt", hotkey.portable_text)

    def test_reserved_f12_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "F12"):
            parse_hotkey("Ctrl+F12")

    def test_reapplying_current_hotkey_does_not_register_a_conflict(self) -> None:
        fake_user32 = Mock()
        fake_user32.RegisterHotKey.return_value = 1
        fake_user32.UnregisterHotKey.return_value = 1
        with patch("desktop_pet.platform_windows.ctypes.WinDLL", return_value=fake_user32):
            hotkey = GlobalHotkey(lambda: None, self.app)
            try:
                self.assertTrue(hotkey.change("Ctrl+Alt+P")[0])
                self.assertTrue(hotkey.change("Ctrl+Alt+P")[0])
                self.assertEqual(fake_user32.RegisterHotKey.call_count, 1)
            finally:
                hotkey.close()

    def test_plain_letter_without_modifier_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "Ctrl"):
            parse_hotkey("P")


if __name__ == "__main__":
    unittest.main()
