from __future__ import annotations

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication

from desktop_pet.controller import FloatingController


class FloatingControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        self.widget = FloatingController()
        self.widget.move(100, 100)
        self.widget.show()
        self.app.processEvents()

    def tearDown(self) -> None:
        self.widget.close()
        self.app.processEvents()

    def test_expand_and_controls_emit_current_values(self) -> None:
        self.widget.set_expanded(True, animate=False)
        self.assertTrue(self.widget.expanded_area.isVisible())

        pet_spy = QSignalSpy(self.widget.togglePetRequested)
        top_spy = QSignalSpy(self.widget.alwaysOnTopRequested)
        size_spy = QSignalSpy(self.widget.sizeRequested)
        sleep_spy = QSignalSpy(self.widget.sleepRequested)
        settings_spy = QSignalSpy(self.widget.settingsRequested)
        hide_spy = QSignalSpy(self.widget.hideRequested)
        quit_spy = QSignalSpy(self.widget.quitRequested)
        self.widget.pet_button.click()
        self.widget.top_button.click()
        self.widget.size_slider.setValue(300)
        self.widget.sleep_button.click()
        self.widget.settings_button.click()
        self.widget.hide_button.click()
        self.widget.quit_button.click()
        self.assertEqual(pet_spy.count(), 1)
        self.assertEqual(top_spy.count(), 1)
        self.assertEqual(top_spy.at(0)[0], False)
        self.assertEqual(size_spy.at(size_spy.count() - 1)[0], 300)
        self.assertEqual(sleep_spy.count(), 1)
        self.assertEqual(settings_spy.count(), 1)
        self.assertEqual(hide_spy.count(), 1)
        self.assertEqual(quit_spy.count(), 1)

    def test_capsule_background_moves_controller(self) -> None:
        before = self.widget.pos()
        start = QPoint(3, self.widget.body.height() // 2)
        end = QPoint(39, start.y())
        QTest.mousePress(self.widget.body, Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(self.widget.body, end, delay=10)
        QTest.mouseRelease(self.widget.body, Qt.MouseButton.LeftButton, pos=end)
        self.app.processEvents()
        self.assertEqual(self.widget.x(), before.x() + (end.x() - start.x()))


if __name__ == "__main__":
    unittest.main()
