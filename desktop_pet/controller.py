from __future__ import annotations

from PySide6.QtCore import QEvent, QPropertyAnimation, QPoint, QRect, Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication, QMouseEvent
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QMenu,
    QSlider,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .geometry import clamp_visible
from .identity import APP_NAME


class FloatingController(QWidget):
    togglePetRequested = Signal()
    sizeRequested = Signal(int)
    alwaysOnTopRequested = Signal(bool)
    settingsRequested = Signal()
    quitRequested = Signal()
    sleepRequested = Signal()
    hideRequested = Signal()
    positionChanged = Signal(int, int)
    expandedChanged = Signal(bool)

    def __init__(self, expanded: bool = False, always_on_top: bool = True) -> None:
        flags = (
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        super().__init__(None, flags)
        self.setObjectName("FloatingController")
        self.setWindowTitle(f"{APP_NAME} Controller")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self._expanded = False
        self._sleeping = False
        self._move_anchor: QPoint | None = None
        self._move_origin: QPoint | None = None
        self._anim: QPropertyAnimation | None = None

        self.body = QFrame(self)
        self.body.setObjectName("capsule")
        self.body.installEventFilter(self)
        self.body.setStyleSheet(
            "#capsule { background: rgba(25, 29, 39, 235); border: 1px solid rgba(255,255,255,32); border-radius: 23px; }"
            "QToolButton { color: #eef2fa; background: transparent; border: 0; border-radius: 16px; padding: 7px; min-width: 28px; min-height: 28px; font-size: 15px; }"
            "QToolButton:hover { background: rgba(255,255,255,20); }"
            "QToolButton:checked { color: #9cf5c6; background: rgba(76, 194, 134, 34); }"
            "QLabel { color: #d9e0ed; font-size: 11px; }"
            "QSlider::groove:horizontal { height: 4px; border-radius: 2px; background: #555e70; }"
            "QSlider::sub-page:horizontal { background: #8be3b0; border-radius: 2px; }"
            "QSlider::handle:horizontal { background: #f4f7fb; width: 12px; margin: -5px 0; border-radius: 6px; }"
        )
        shadow = QGraphicsDropShadowEffect(self.body)
        shadow.setBlurRadius(22)
        shadow.setOffset(0, 5)
        shadow.setColor(QColor(0, 0, 0, 100))
        self.body.setGraphicsEffect(shadow)

        row = QHBoxLayout(self.body)
        row.setContentsMargins(11, 5, 9, 5)
        row.setSpacing(4)
        self.pet_button = self._button("●", "펫 표시 또는 숨기기", self.togglePetRequested.emit)
        self.pet_button.setObjectName("petToggle")
        row.addWidget(self.pet_button)
        self.pet_label = QLabel("펫")
        row.addWidget(self.pet_label)

        self.expanded_area = QWidget(self.body)
        extra = QHBoxLayout(self.expanded_area)
        extra.setContentsMargins(4, 0, 0, 0)
        extra.setSpacing(3)
        self.size_label = QLabel("크기")
        extra.addWidget(self.size_label)
        self.size_slider = QSlider(Qt.Orientation.Horizontal)
        self.size_slider.setObjectName("petSize")
        self.size_slider.setRange(64, 720)
        self.size_slider.setFixedWidth(88)
        self.size_slider.setToolTip("펫 크기")
        self.size_slider.valueChanged.connect(self.sizeRequested.emit)
        extra.addWidget(self.size_slider)
        self.sleep_button = self._button("☾", "수면 또는 깨우기", self.sleepRequested.emit)
        self.sleep_button.setObjectName("sleepToggle")
        extra.addWidget(self.sleep_button)
        self.top_button = self._button("↑", "항상 위에 표시 전환", self._top_clicked)
        self.top_button.setObjectName("alwaysOnTop")
        self.top_button.setCheckable(True)
        self.top_button.setChecked(always_on_top)
        extra.addWidget(self.top_button)
        self.settings_button = self._button("⚙", "설정 열기", self.settingsRequested.emit)
        extra.addWidget(self.settings_button)
        self.hide_button = self._button("–", "컨트롤러 숨기기", self.hideRequested.emit)
        extra.addWidget(self.hide_button)
        self.quit_button = self._button("⏻", "프로그램 종료", self.quitRequested.emit)
        extra.addWidget(self.quit_button)
        row.addWidget(self.expanded_area)
        self.expand_button = self._button("⌄", "컨트롤러 펼치기", self.toggle_expanded)
        self.expand_button.setObjectName("expandMenu")
        row.addWidget(self.expand_button)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(self.body)
        self.set_pet_visible(True)
        self.set_expanded(expanded, animate=False)
        self.adjustSize()

    def _button(self, text: str, tooltip: str, callback) -> QToolButton:
        button = QToolButton(self.body)
        button.setText(text)
        button.setToolTip(tooltip)
        button.setAccessibleName(tooltip)
        button.clicked.connect(callback)
        return button

    def _top_clicked(self, checked: bool) -> None:
        self.alwaysOnTopRequested.emit(checked)

    def set_pet_visible(self, visible: bool) -> None:
        self.pet_button.setText("●" if visible else "○")
        self.pet_button.setToolTip("펫 숨기기" if visible else "펫 표시")
        self.pet_button.setAccessibleName(self.pet_button.toolTip())
        self.pet_button.setProperty("visibleState", visible)

    def set_pet_width(self, width: int) -> None:
        self.size_slider.blockSignals(True)
        self.size_slider.setValue(max(64, min(720, width)))
        self.size_slider.blockSignals(False)

    @property
    def is_expanded(self) -> bool:
        return self._expanded

    def set_sleeping(self, sleeping: bool) -> None:
        self._sleeping = sleeping
        self.sleep_button.setText("☀" if sleeping else "☾")
        self.sleep_button.setToolTip("깨우기" if sleeping else "수면 전환")
        self.sleep_button.setAccessibleName(self.sleep_button.toolTip())

    def set_sleep_available(self, available: bool) -> None:
        self.sleep_button.setEnabled(available)
        if available:
            self.set_sleeping(self._sleeping)
        else:
            self.sleep_button.setToolTip("수면 애니메이션 없음")
            self.sleep_button.setAccessibleName(self.sleep_button.toolTip())

    def set_always_on_top(self, enabled: bool) -> None:
        self.top_button.setChecked(enabled)

    def set_expanded(self, expanded: bool, animate: bool = True) -> None:
        if self._expanded == expanded:
            self.expanded_area.setVisible(expanded)
            return
        self._expanded = expanded
        self.expanded_area.setVisible(expanded)
        self.expand_button.setText("⌃" if expanded else "⌄")
        self.expand_button.setToolTip("컨트롤러 접기" if expanded else "컨트롤러 펼치기")
        self.expand_button.setAccessibleName(self.expand_button.toolTip())
        self.adjustSize()
        target = self.sizeHint()
        start = self.size()
        if not animate or not self.isVisible() or start.isEmpty():
            self.resize(target)
        else:
            self._anim = QPropertyAnimation(self, b"size", self)
            self._anim.setDuration(150)
            self._anim.setStartValue(start)
            self._anim.setEndValue(target)
            self._anim.start()
        self.expandedChanged.emit(expanded)

    def toggle_expanded(self) -> None:
        self.set_expanded(not self._expanded)

    def restore_position(self, x: int | None, y: int | None, fallback: QPoint | None = None) -> None:
        if x is None or y is None:
            if fallback is None:
                screen = self.screen() or QGuiApplication.primaryScreen()
                geometry = screen.availableGeometry() if screen else QRect(0, 0, 1280, 720)
                fallback = QPoint(geometry.right() - self.width() - 38, geometry.bottom() - self.height() - 240)
            target = QRect(fallback, self.size())
        else:
            target = QRect(int(x), int(y), self.width(), self.height())
        self.setGeometry(clamp_visible(target))

    def apply_always_on_top(self, _enabled: bool) -> None:
        # The controller stays above other windows so its floating controls remain reachable.
        self.raise_()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        constrained = clamp_visible(self.geometry())
        if constrained.topLeft() != self.pos():
            self.move(constrained.topLeft())

    def moveEvent(self, event) -> None:
        super().moveEvent(event)
        self.positionChanged.emit(self.x(), self.y())

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.childAt(event.position().toPoint()) in (self.body, None):
            self._move_anchor = event.globalPosition().toPoint()
            self._move_origin = self.pos()
            event.accept()
            return
        super().mousePressEvent(event)

    def eventFilter(self, watched, event) -> bool:
        if watched is self.body:
            if event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                self._move_anchor = event.globalPosition().toPoint()
                self._move_origin = self.pos()
                return True
            if (
                event.type() == QEvent.Type.MouseMove
                and self._move_anchor is not None
                and self._move_origin is not None
            ):
                delta = event.globalPosition().toPoint() - self._move_anchor
                self.move(clamp_visible(QRect(self._move_origin + delta, self.size())).topLeft())
                return True
            if event.type() == QEvent.Type.MouseButtonRelease:
                self._move_anchor = None
                self._move_origin = None
                return True
        return super().eventFilter(watched, event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._move_anchor is not None and self._move_origin is not None:
            delta = event.globalPosition().toPoint() - self._move_anchor
            self.move(clamp_visible(QRect(self._move_origin + delta, self.size())).topLeft())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._move_anchor = None
        self._move_origin = None
        super().mouseReleaseEvent(event)

    def contextMenuEvent(self, event) -> None:
        menu = QMenu(self)
        hide = menu.addAction("컨트롤러 숨기기")
        chosen = menu.exec(event.globalPos())
        if chosen is hide:
            self.hideRequested.emit()
