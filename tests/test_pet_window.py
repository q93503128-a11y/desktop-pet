from __future__ import annotations

import os
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from desktop_pet.character import load_character, load_image
from desktop_pet.pet_window import PetWindow


class PetWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])
        folder = Path(__file__).resolve().parents[1] / "assets" / "characters" / "orbit_mote"
        cls.character = load_character(folder / "character.json")

    def test_resize_keeps_character_ratio_and_topmost_can_toggle(self) -> None:
        window = PetWindow(always_on_top=True)
        try:
            frame = self.character.animations["idle"].frames[0]
            window.set_frame(load_image(str(frame.path)))
            window.set_width(240, persist=False)
            self.assertEqual(window.width(), 240)
            self.assertEqual(window.height(), round(240 * 208 / 192))
            self.assertTrue(window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)

            window.apply_always_on_top(False)
            self.assertFalse(window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
            window.apply_always_on_top(True)
            self.assertTrue(window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
            self.assertTrue(window.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground))
        finally:
            window.close()

    def test_visible_non_topmost_window_keeps_transparency_and_no_focus_flags(self) -> None:
        window = PetWindow(always_on_top=False)
        try:
            frame = self.character.animations["idle"].frames[0]
            window.set_frame(load_image(str(frame.path)))
            window.show()
            self.app.processEvents()

            self.assertTrue(window.isVisible())
            self.assertFalse(window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
            self.assertTrue(window.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus)
            self.assertTrue(window.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground))
            self.assertTrue(window.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating))
        finally:
            window.close()


if __name__ == "__main__":
    unittest.main()
