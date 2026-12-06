from __future__ import annotations

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QHelpEvent
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication, QToolTip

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

    def test_name_area_moves_controller_without_interfering_with_buttons(self) -> None:
        before = self.widget.pos()
        label = self.widget.pet_label
        start = label.rect().center()
        end = start + QPoint(32, 0)
        QTest.mousePress(label, Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(label, end, delay=10)
        QTest.mouseRelease(label, Qt.MouseButton.LeftButton, pos=end)
        self.app.processEvents()
        self.assertEqual(self.widget.x(), before.x() + 32)

    def test_collapse_recomputes_real_geometry_and_visibility(self) -> None:
        initial_width = self.widget.width()
        self.widget.set_expanded(True, animate=False)
        self.app.processEvents()
        self.assertGreater(self.widget.width(), initial_width)
        self.assertTrue(all(button.isVisible() for button in (
            self.widget.size_slider, self.widget.sleep_button, self.widget.top_button,
            self.widget.settings_button, self.widget.hide_button, self.widget.quit_button,
        )))

        self.widget.set_expanded(False, animate=False)
        self.app.processEvents()
        self.assertEqual(self.widget.width(), self.widget.sizeHint().width())
        self.assertTrue(all(not button.isVisible() for button in (
            self.widget.size_slider, self.widget.sleep_button, self.widget.top_button,
            self.widget.settings_button, self.widget.hide_button, self.widget.quit_button,
        )))

    def test_interrupted_and_repeated_transitions_finish_at_last_request(self) -> None:
        self.widget.set_expanded(True, animate=True)
        self.app.processEvents()
        self.widget.set_expanded(False, animate=True)
        self.app.processEvents()
        for index in range(40):
            self.widget.set_expanded(index % 2 == 0, animate=True)
            self.app.processEvents()
            QTest.qWait(4)
        self.widget.set_expanded(False, animate=True)
        QTest.qWait(240)
        self.app.processEvents()
        self.assertFalse(self.widget.is_expanded)
        self.assertFalse(self.widget.expanded_area.isVisible())
        self.assertEqual(self.widget.width(), self.widget.sizeHint().width())

    def test_expansion_stays_on_screen_near_right_edge(self) -> None:
        screen = self.widget.screen()
        available = screen.availableGeometry()
        start_x = available.right() - self.widget.width() - 8
        self.widget.move(start_x, max(available.top(), self.widget.y()))
        self.app.processEvents()
        self.widget.set_expanded(True, animate=False)
        self.app.processEvents()
        self.assertLessEqual(self.widget.geometry().right(), available.right())
        expanded_right = self.widget.geometry().right()
        self.widget.set_expanded(False, animate=False)
        self.assertEqual(self.widget.geometry().right(), expanded_right)

    def test_restoring_expanded_controller_keeps_it_in_work_area(self) -> None:
        available = self.widget.screen().availableGeometry()
        self.widget.set_expanded(True, animate=False)
        self.widget.restore_position(available.right() - 60, available.bottom() - 40)
        self.assertGreaterEqual(self.widget.geometry().left(), available.left())
        self.assertLessEqual(self.widget.geometry().right(), available.right())
        self.assertGreaterEqual(self.widget.geometry().top(), available.top())
        self.assertLessEqual(self.widget.geometry().bottom(), available.bottom())

    def test_long_character_name_is_elided_and_preserved_in_tooltip(self) -> None:
        full_name = "긴 캐릭터 이름 " * 30
        self.widget.set_character_name(full_name)
        self.app.processEvents()
        self.assertLessEqual(self.widget.pet_label.width(), 140)
        self.assertIn("…", self.widget.pet_label.text())
        self.assertEqual(self.widget.pet_label.toolTip(), full_name)

    def test_dynamic_tooltips_show_hide_and_do_not_take_focus(self) -> None:
        self.widget.set_expanded(True, animate=False)
        self.widget.set_pet_visible(True)
        self.widget.set_sleeping(False)
        self.widget.set_always_on_top(True)
        self.assertEqual(self.widget.pet_button.toolTip(), "펫 숨기기")
        self.assertEqual(self.widget.sleep_button.toolTip(), "수면 전환")
        self.assertEqual(self.widget.top_button.toolTip(), "항상 위 끄기")
        self.assertEqual(self.widget.expand_button.toolTip(), "컨트롤러 접기")
        self.assertTrue(self.widget.size_slider.toolTip())
        self.assertTrue(all(button.toolTip() for button in self.widget.findChildren(type(self.widget.pet_button))))

        button = self.widget.top_button
        local = button.rect().center()
        before = self.app.activeWindow()
        QApplication.sendEvent(button, QHelpEvent(QEvent.Type.ToolTip, local, button.mapToGlobal(local)))
        self.app.processEvents()
        self.assertTrue(QToolTip.isVisible())
        self.assertEqual(QToolTip.text(), "항상 위 끄기")
        self.assertIs(self.app.activeWindow(), before)
        dismissed: list[bool] = []
        original_dismiss = self.widget._dismiss_tooltip
        self.widget._dismiss_tooltip = lambda *_args: (dismissed.append(True), original_dismiss())
        QApplication.sendEvent(button, QEvent(QEvent.Type.Leave))
        self.app.processEvents()
        self.assertTrue(dismissed)
        self.widget._dismiss_tooltip = original_dismiss

        QApplication.sendEvent(button, QHelpEvent(QEvent.Type.ToolTip, local, button.mapToGlobal(local)))
        self.app.processEvents()
        QTest.mouseClick(button, Qt.MouseButton.LeftButton, pos=local)
        self.app.processEvents()
        self.assertFalse(QToolTip.isVisible())

        self.widget.set_pet_visible(False)
        self.widget.set_sleeping(True)
        self.widget.set_always_on_top(False)
        self.widget.set_expanded(False, animate=False)
        self.assertEqual(self.widget.pet_button.toolTip(), "펫 표시")
        self.assertEqual(self.widget.sleep_button.toolTip(), "깨우기")
        self.assertEqual(self.widget.top_button.toolTip(), "항상 위 켜기")
        self.assertEqual(self.widget.expand_button.toolTip(), "컨트롤러 펼치기")
        self.widget.set_sleep_available(False)
        self.assertFalse(self.widget.sleep_button.isEnabled())
        self.assertIn("지원하지 않습니다", self.widget.sleep_button.toolTip())


if __name__ == "__main__":
    unittest.main()
