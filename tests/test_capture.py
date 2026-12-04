from __future__ import annotations

import unittest

from PySide6.QtGui import QColor, QImage

from desktop_pet.app import compose_widget_capture


class CaptureCompositionTests(unittest.TestCase):
    def test_only_supplied_visible_widgets_are_composited(self) -> None:
        pet = QImage(40, 20, QImage.Format.Format_ARGB32_Premultiplied)
        pet.fill(QColor("#ff0000"))
        capture = compose_widget_capture([pet])
        self.assertEqual(capture.size(), QImage(360, 260, QImage.Format.Format_ARGB32_Premultiplied).size())
        self.assertEqual(capture.pixelColor(30, 120), QColor("#ff0000"))

    def test_no_visible_windows_produces_neutral_capture(self) -> None:
        capture = compose_widget_capture([])
        self.assertEqual(capture.size(), QImage(360, 260, QImage.Format.Format_ARGB32_Premultiplied).size())
        self.assertEqual(capture.pixelColor(0, 0), QColor("#eef1f6"))


if __name__ == "__main__":
    unittest.main()
