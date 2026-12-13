from __future__ import annotations

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt, QSize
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

    def _hover(self, widget) -> None:
        QTest.mouseMove(widget, widget.rect().center(), delay=10)
        self.app.processEvents()

    def _wait_for_tooltip(self, widget) -> None:
        self._hover(widget)
        QTest.qWait(530)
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

    def test_capsule_and_button_states_render_with_rounded_edges(self) -> None:
        self.widget.set_expanded(False, animate=False)
        self.app.processEvents()
        self.assertEqual(self.widget.pet_button.size(), QSize(40, 40))
        self.assertGreaterEqual(self.widget.height(), 56)
        image = self.widget.grab().toImage()
        self.assertEqual(image.pixelColor(0, 0).alpha(), 0)
        pet = self.widget.pet_button.geometry()
        self.assertNotEqual(
            image.pixelColor(pet.x() + 1, pet.y() + 1).rgb(),
            image.pixelColor(pet.center().x(), pet.center().y()).rgb(),
        )

        self.widget.set_expanded(True, animate=False)
        self.widget.set_always_on_top(True)
        self.app.processEvents()
        image = self.widget.grab().toImage()
        top = self.widget.top_button.geometry()
        self.assertNotEqual(
            image.pixelColor(top.x() + 1, top.y() + 1).rgb(),
            image.pixelColor(top.center().x(), top.center().y()).rgb(),
        )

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

    def test_hover_tooltip_uses_actual_hover_delay_and_does_not_take_focus(self) -> None:
        self.widget.set_expanded(True, animate=False)
        self.widget.set_always_on_top(True)
        self.assertEqual(self.widget.pet_button.toolTip(), "펫 숨기기")
        self.assertEqual(self.widget.sleep_button.toolTip(), "잠자기")
        self.assertEqual(self.widget.top_button.toolTip(), "항상 위 끄기")
        self.assertEqual(self.widget.expand_button.toolTip(), "접기")
        self.assertTrue(self.widget.size_slider.toolTip())
        self.assertTrue(all(button.toolTip() for button in self.widget.findChildren(type(self.widget.pet_button))))

        button = self.widget.top_button
        before = self.app.activeWindow()
        self._hover(button)
        QTest.qWait(420)
        self.assertFalse(self.widget._tooltip_popup.isVisible())
        QTest.qWait(120)
        self.app.processEvents()
        self.assertTrue(self.widget._tooltip_popup.isVisible())
        self.assertEqual(self.widget._tooltip_popup.text(), "항상 위 끄기")
        self.assertIs(self.app.activeWindow(), before)
        self.assertTrue(self.widget._tooltip_popup.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents))
        self.assertTrue(self.widget._tooltip_popup.windowFlags() & Qt.WindowType.WindowTransparentForInput)
        self.assertTrue(self.widget._tooltip_popup.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus)

        # Repeated snapshots with unchanged values must not cancel an active hover tip.
        self.widget.set_pet_visible(True)
        self.widget.set_sleeping(False)
        self.widget.set_sleep_available(True)
        self.widget.set_always_on_top(True)
        self.app.processEvents()
        self.assertTrue(self.widget._tooltip_popup.isVisible())

        # A changed state updates the visible tooltip without closing it.
        self.widget.set_always_on_top(False)
        self.app.processEvents()
        self.assertTrue(self.widget._tooltip_popup.isVisible())
        self.assertEqual(self.widget._tooltip_popup.text(), "항상 위 켜기")

        QTest.mouseMove(button, QPoint(-8, -8), delay=10)
        QTest.qWait(50)
        self.app.processEvents()
        self.assertFalse(self.widget._tooltip_popup.isVisible())

    def test_sleep_animation_state_updates_hover_tooltip_in_place(self) -> None:
        self.widget.set_expanded(True, animate=False)
        self._wait_for_tooltip(self.widget.sleep_button)
        self.assertTrue(self.widget._tooltip_popup.isVisible())
        self.assertEqual(self.widget._tooltip_popup.text(), "잠자기")
        self.widget.set_sleeping(True)
        self.app.processEvents()
        self.assertTrue(self.widget._tooltip_popup.isVisible())
        self.assertEqual(self.widget._tooltip_popup.text(), "깨우기")

    def test_tooltip_changes_between_controls_and_closes_on_click_hide_and_collapse(self) -> None:
        self.widget.set_expanded(True, animate=False)
        self._wait_for_tooltip(self.widget.top_button)
        self.assertEqual(self.widget._tooltip_popup.text(), "항상 위 끄기")

        self._hover(self.widget.settings_button)
        QTest.qWait(30)
        self.assertTrue(self.widget._tooltip_popup.isVisible())
        self.assertEqual(self.widget._tooltip_popup.text(), "관리창 열기")

        QTest.mouseClick(self.widget.settings_button, Qt.MouseButton.LeftButton)
        self.app.processEvents()
        self.assertFalse(self.widget._tooltip_popup.isVisible())

        self._wait_for_tooltip(self.widget.top_button)
        self.widget.set_expanded(False, animate=False)
        self.app.processEvents()
        self.assertFalse(self.widget._tooltip_popup.isVisible())

        self.widget.set_expanded(True, animate=False)
        self._wait_for_tooltip(self.widget.hide_button)
        self.widget.hide()
        self.app.processEvents()
        self.assertFalse(self.widget._tooltip_popup.isVisible())

    def test_tooltip_fits_near_screen_edges(self) -> None:
        self.widget.set_expanded(True, animate=False)
        screen = self.widget.screen()
        available = screen.availableGeometry()
        self.widget.move(available.right() - self.widget.width() - 2,
                         available.bottom() - self.widget.height() - 2)
        self.app.processEvents()
        self._wait_for_tooltip(self.widget.quit_button)
        geometry = self.widget._tooltip_popup.geometry()
        self.assertGreaterEqual(geometry.left(), available.left())
        self.assertLessEqual(geometry.right(), available.right())
        self.assertGreaterEqual(geometry.top(), available.top())
        self.assertLessEqual(geometry.bottom(), available.bottom())

    def test_every_controller_control_has_hover_text(self) -> None:
        self.widget.set_expanded(True, animate=False)
        controls = self.widget.findChildren(type(self.widget.pet_button)) + [self.widget.size_slider]
        self.assertEqual(len(controls), 7 + 1)
        for control in controls:
            self._wait_for_tooltip(control)
            self.assertTrue(self.widget._tooltip_popup.isVisible(), control.objectName())
            self.assertEqual(self.widget._tooltip_popup.text(), control.toolTip())

    def test_unsupported_sleep_control_keeps_disabled_state_and_explains_on_hover(self) -> None:
        self.widget.set_expanded(True, animate=False)
        self.widget.set_sleep_available(False)
        self.app.processEvents()
        self.assertFalse(self.widget.sleep_button.isEnabled())
        self.assertTrue(self.widget._sleep_tooltip_sensor.isVisible())
        self.assertEqual(self.widget._sleep_tooltip_sensor.geometry(), self.widget.sleep_button.geometry())

        spy = QSignalSpy(self.widget.sleepRequested)
        self._wait_for_tooltip(self.widget._sleep_tooltip_sensor)
        self.assertTrue(self.widget._tooltip_popup.isVisible())
        self.assertIn("지원하지 않습니다", self.widget._tooltip_popup.text())
        QTest.mouseClick(self.widget._sleep_tooltip_sensor, Qt.MouseButton.LeftButton)
        self.assertEqual(spy.count(), 0)

        self.widget.set_expanded(False, animate=False)
        self.assertFalse(self.widget._tooltip_popup.isVisible())
        self.widget.set_sleep_available(True)
        self.assertFalse(self.widget._sleep_tooltip_sensor.isVisible())

    def test_dynamic_tooltips_hide_on_leave_and_follow_state(self) -> None:
        self.widget.set_pet_visible(True)
        self.widget.set_sleeping(False)
        self.widget.set_always_on_top(True)
        self.widget.set_expanded(True, animate=False)
        self.assertEqual(self.widget.pet_button.toolTip(), "펫 숨기기")
        self.assertEqual(self.widget.sleep_button.toolTip(), "잠자기")
        self.assertEqual(self.widget.top_button.toolTip(), "항상 위 끄기")
        self.assertEqual(self.widget.expand_button.toolTip(), "접기")

        self.widget.set_pet_visible(False)
        self.widget.set_sleeping(True)
        self.widget.set_always_on_top(False)
        self.widget.set_expanded(False, animate=False)
        self.assertEqual(self.widget.pet_button.toolTip(), "펫 표시")
        self.assertEqual(self.widget.sleep_button.toolTip(), "깨우기")
        self.assertEqual(self.widget.top_button.toolTip(), "항상 위 켜기")
        self.assertEqual(self.widget.expand_button.toolTip(), "펼치기")
        self.widget.set_sleep_available(False)
        self.assertFalse(self.widget.sleep_button.isEnabled())
        self.assertIn("지원하지 않습니다", self.widget.sleep_button.toolTip())


if __name__ == "__main__":
    unittest.main()
