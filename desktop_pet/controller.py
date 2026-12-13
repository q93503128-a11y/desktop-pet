from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QEvent, QPropertyAnimation, QPoint, QRect, QSize, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QMouseEvent, QPainter, QPainterPath, QPen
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
from .ui_theme import icon


class _SoftTooltip(QLabel):
    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        painter.fillRect(event.rect(), Qt.GlobalColor.transparent)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        path = QPainterPath()
        path.addRoundedRect(self.rect().adjusted(0.5, 0.5, -0.5, -0.5), 8, 8)
        painter.setPen(QPen(QColor(147, 129, 176, 110), 1))
        painter.setBrush(QColor(255, 255, 255, 248))
        painter.drawPath(path)
        painter.end()
        super().paintEvent(event)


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
        self._expanded: bool | None = None
        self._sleeping: bool | None = None
        self._pet_visible: bool | None = None
        self._sleep_available: bool | None = None
        self._always_on_top: bool | None = None
        self._character_name = APP_NAME
        self._move_anchor: QPoint | None = None
        self._move_origin: QPoint | None = None
        self._anim: QPropertyAnimation | None = None
        self._transition_serial = 0
        self._expand_from_right = False
        self._drag_widgets: set[QWidget] = set()
        self._tooltip_widgets: set[QWidget] = set()
        self._tooltip_hover_widget: QWidget | None = None
        self._tooltip_timer = QTimer(self)
        self._tooltip_timer.setSingleShot(True)
        self._tooltip_timer.setInterval(500)
        self._tooltip_timer.timeout.connect(self._show_hover_tooltip)
        self._tooltip_leave_timer = QTimer(self)
        self._tooltip_leave_timer.setSingleShot(True)
        self._tooltip_leave_timer.timeout.connect(self._dismiss_tooltip_if_left)
        tooltip_flags = (
            Qt.WindowType.ToolTip
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self._tooltip_popup = _SoftTooltip(self, tooltip_flags)
        self._tooltip_popup.setObjectName("controllerTooltip")
        self._tooltip_popup.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._tooltip_popup.setContentsMargins(9, 6, 9, 6)
        self._tooltip_popup.setStyleSheet(
            "QLabel#controllerTooltip { color:#39364A; background-color:transparent; border:none; }"
        )
        self._tooltip_popup.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self._tooltip_popup.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._tooltip_popup.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._tooltip_popup.setAccessibleName("컨트롤러 도움말")

        self.body = QFrame(self)
        self.body.setObjectName("controllerCapsule")
        self.body.installEventFilter(self)
        self.body.setStyleSheet(
            "#controllerCapsule { background-color: rgba(255,255,255,232); "
            "border: 1px solid rgba(147,129,176,58); border-radius: 25px; }"
        )
        shadow = QGraphicsDropShadowEffect(self.body)
        shadow.setBlurRadius(24)
        shadow.setOffset(0, 6)
        shadow.setColor(QColor(75, 57, 100, 35))
        self.body.setGraphicsEffect(shadow)

        row = QHBoxLayout(self.body)
        row.setContentsMargins(11, 8, 10, 8)
        row.setSpacing(8)
        self.pet_button = self._button("펫 표시 또는 숨기기", self.togglePetRequested.emit)
        self.pet_button.setObjectName("petToggle")
        self.pet_button.setFixedSize(40, 40)
        self.pet_button.setProperty("primary", True)
        row.addWidget(self.pet_button)

        identity = QVBoxLayout()
        identity.setSpacing(1)
        self.pet_label = QLabel("DesktopPet")
        self.pet_label.setObjectName("petName")
        self.pet_label.setMinimumWidth(0)
        self.pet_label.setMaximumWidth(140)
        self.pet_label.setStyleSheet("color: #39364A; font-size: 12px; font-weight: 650;")
        self.status_label = QLabel("표시 중")
        self.status_label.setStyleSheet("color: #827C8F; font-size: 10px;")
        identity.addWidget(self.pet_label)
        identity.addWidget(self.status_label)
        identity_box = QWidget(self.body)
        identity_box.setLayout(identity)
        identity.setContentsMargins(0, 0, 0, 0)
        identity.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        identity_box.setMinimumWidth(70)
        identity_box.setMaximumWidth(150)
        for widget in (identity_box, self.pet_label, self.status_label):
            widget.installEventFilter(self)
            self._drag_widgets.add(widget)
        row.addWidget(identity_box)

        self.expanded_area = QWidget(self.body)
        extra = QHBoxLayout(self.expanded_area)
        extra.setContentsMargins(5, 0, 0, 0)
        extra.setSpacing(4)
        self.size_label = QLabel("크기")
        self.size_label.setStyleSheet("color: #827C8F; font-size: 11px;")
        extra.addWidget(self.size_label)
        self.size_slider = QSlider(Qt.Orientation.Horizontal)
        self.size_slider.setObjectName("petSize")
        self.size_slider.setRange(64, 720)
        self.size_slider.setFixedWidth(92)
        self.size_value = QLabel("168")
        self.size_value.setMinimumWidth(28)
        self.size_value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.size_value.setStyleSheet("color:#514A62;font-size:10px;font-weight:600")
        self.size_slider.setToolTip("펫 크기 조절")
        self.size_slider.setAccessibleName("펫 크기")
        self.size_slider.valueChanged.connect(self._on_size_changed)
        extra.addWidget(self.size_slider)
        extra.addWidget(self.size_value)
        self.sleep_button = self._button("수면 또는 깨우기", self.sleepRequested.emit)
        self.sleep_button.setObjectName("sleepToggle")
        self.sleep_button.setIcon(icon("moon", "#806AA9", 18))
        extra.addWidget(self.sleep_button)
        self.top_button = self._button("항상 위에 표시 전환", self._top_clicked)
        self.top_button.setObjectName("alwaysOnTop")
        self.top_button.setCheckable(True)
        self.top_button.setChecked(always_on_top)
        self.top_button.setIcon(icon("app-window", "#806AA9" if always_on_top else "#827C8F", 18))
        extra.addWidget(self.top_button)
        self.settings_button = self._button("관리창 열기", self.settingsRequested.emit)
        self.settings_button.setIcon(icon("settings-2", "#766E82", 18))
        extra.addWidget(self.settings_button)
        self.hide_button = self._button("컨트롤러 숨기기", self.hideRequested.emit)
        self.hide_button.setIcon(icon("eye-off", "#766E82", 18))
        extra.addWidget(self.hide_button)
        self.quit_button = self._button("프로그램 종료", self.quitRequested.emit)
        self.quit_button.setIcon(icon("power", "#BD6F7D", 18))
        self.quit_button.setProperty("danger", True)
        extra.addWidget(self.quit_button)
        row.addWidget(self.expanded_area)
        self.expand_button = self._button("펼치기", self.toggle_expanded)
        self.expand_button.setObjectName("expandMenu")
        row.addWidget(self.expand_button)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(self.body)

        # Disabled Qt controls do not receive hover events. Keep their visible
        # disabled state and use an invisible sibling only as the hover target.
        self._sleep_tooltip_sensor = QWidget(self.expanded_area)
        self._sleep_tooltip_sensor.setObjectName("sleepTooltipTarget")
        self._sleep_tooltip_sensor.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self._sleep_tooltip_sensor.setMouseTracking(True)
        self._sleep_tooltip_sensor.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self._sleep_tooltip_sensor.setToolTip(self.sleep_button.toolTip())
        self._sleep_tooltip_sensor.hide()

        self.setStyleSheet(
            "QToolButton { color: #514A62; background-color: transparent; border: 1px solid transparent; border-radius: 17px; padding: 2px; }"
            "QToolButton:hover { background-color: #F0EBF8; border-color: #E2D9EE; }"
            "QToolButton:pressed { background-color: #E5DCF1; border-color: #CFC1E4; }"
            "QToolButton:checked { color: #624B89; background-color: #EAE3F3; border: 1px solid #BBA9D5; }"
            "QToolButton:focus { border: 2px solid #9A86C3; }"
            "QToolButton:disabled { color: #AAA4B4; }"
            "QToolButton[primary='true'] { background-color: #F0EBF8; border-color: #E2D9EE; }"
            "QToolButton[danger='true']:hover { color: #A95E6D; background-color: #FBF1F3; }"
            "QSlider::groove:horizontal { height: 4px; border-radius: 2px; background-color: #E5DFEB; }"
            "QSlider::sub-page:horizontal { background-color: #9A86C3; border-radius: 2px; }"
            "QSlider::handle:horizontal { background-color: #FFFFFF; width: 12px; margin: -5px 0; border: 1px solid #B6A6CE; border-radius: 6px; }"
            "QToolTip { color:#39364A; background-color:#FFFFFF; border:1px solid #D8CDE5; padding:6px 9px; border-radius:8px; }"
        )
        for widget in self.findChildren(QToolButton) + [self.size_slider, self._sleep_tooltip_sensor]:
            widget.installEventFilter(self)
            widget.setMouseTracking(True)
            widget.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
            self._tooltip_widgets.add(widget)
        self.size_slider.setToolTip("펫 크기 조절 · 168 px")
        self.set_pet_visible(True)
        self.set_sleep_available(True)
        self.set_always_on_top(always_on_top)
        self.set_expanded(expanded, animate=False)

    def _button(self, tooltip: str, callback) -> QToolButton:
        button = QToolButton(self.body)
        button.setToolTip(tooltip)
        button.setAccessibleName(tooltip)
        button.setAutoRaise(True)
        button.setIconSize(QSize(18, 18))
        button.setFixedSize(40, 40)
        button.clicked.connect(callback)
        button.clicked.connect(self._dismiss_tooltip)
        return button

    def _top_clicked(self, checked: bool) -> None:
        self.set_always_on_top(checked)
        self.alwaysOnTopRequested.emit(checked)

    def set_character_name(self, name: str) -> None:
        name = str(name)
        if self._character_name == name:
            return
        self._character_name = name
        self.pet_label.setToolTip(self._character_name)
        self._update_character_label()

    def _update_character_label(self) -> None:
        available = max(24, self.pet_label.maximumWidth())
        metrics = self.pet_label.fontMetrics()
        self.pet_label.setText(metrics.elidedText(
            self._character_name, Qt.TextElideMode.ElideRight, available
        ))

    def set_pet_visible(self, visible: bool) -> None:
        visible = bool(visible)
        changed = self._pet_visible is None or self._pet_visible != visible
        self._pet_visible = visible
        label = "펫 숨기기" if visible else "펫 표시"
        if changed or self.pet_button.property("visibleState") != visible:
            self.pet_button.setIcon(icon("eye" if visible else "eye-off", "#806AA9", 20))
            self.pet_button.setProperty("visibleState", visible)
        self._set_tooltip_text(self.pet_button, label)
        status = "표시 중" if visible else "숨김"
        if self.status_label.text() != status:
            self.status_label.setText(status)

    def set_pet_width(self, width: int) -> None:
        width = max(64, min(720, int(width)))
        self.size_slider.blockSignals(True)
        self.size_slider.setValue(width)
        self.size_slider.blockSignals(False)
        self._update_size_label(self.size_slider.value())

    def _on_size_changed(self, width: int) -> None:
        self._update_size_label(width)
        self.sizeRequested.emit(width)

    def _update_size_label(self, width: int) -> None:
        self.size_value.setText(str(width))
        tip = f"펫 크기 조절 · {width} px"
        self._set_tooltip_text(self.size_slider, tip)

    @property
    def is_expanded(self) -> bool:
        return bool(self._expanded)

    def set_sleeping(self, sleeping: bool) -> None:
        sleeping = bool(sleeping)
        changed = self._sleeping is None or self._sleeping != sleeping
        self._sleeping = sleeping
        if changed:
            self.sleep_button.setIcon(icon("sun" if sleeping else "moon", "#806AA9", 18))
        label = "이 캐릭터는 수면 전환을 지원하지 않습니다" if self._sleep_available is False else (
            "깨우기" if sleeping else "잠자기"
        )
        self._set_tooltip_text(self.sleep_button, label)

    def set_sleep_available(self, available: bool) -> None:
        available = bool(available)
        changed = self._sleep_available is None or self._sleep_available != available
        self._sleep_available = available
        if changed or self.sleep_button.isEnabled() != available:
            self.sleep_button.setEnabled(available)
        if available:
            self._sleep_tooltip_sensor.hide()
        else:
            layout = self.expanded_area.layout()
            if layout is not None:
                layout.activate()
            self._sleep_tooltip_sensor.setGeometry(self.sleep_button.geometry())
            self._sleep_tooltip_sensor.raise_()
            self._sleep_tooltip_sensor.show()
        self.set_sleeping(bool(self._sleeping))

    def set_always_on_top(self, enabled: bool) -> None:
        enabled = bool(enabled)
        changed = self._always_on_top is None or self._always_on_top != enabled
        self._always_on_top = enabled
        if self.top_button.isChecked() != enabled:
            self.top_button.setChecked(enabled)
            changed = True
        if changed:
            self.top_button.setIcon(icon("app-window", "#806AA9" if enabled else "#827C8F", 18))
        label = "항상 위 끄기" if enabled else "항상 위 켜기"
        self._set_tooltip_text(self.top_button, label)

    def set_expanded(self, expanded: bool, animate: bool = True) -> None:
        expanded = bool(expanded)
        same_state = self._expanded == expanded
        if self._anim is not None:
            self._anim.stop()
            self._anim.deleteLater()
            self._anim = None
        self._transition_serial += 1
        serial = self._transition_serial
        current = QRect(self.geometry())
        previous_expanded = self._expanded
        if self._expanded == expanded:
            self.expanded_area.setVisible(expanded)
        else:
            self._expanded = expanded
            self.expanded_area.setVisible(expanded)
        self._expanded = expanded
        label = "접기" if expanded else "펼치기"
        self.expand_button.setIcon(icon("arrow-left" if expanded else "arrow-right", "#514A62", 17))
        self.expand_button.setToolTip(label)
        self.expand_button.setAccessibleName(label)
        self._dismiss_tooltip()
        self._invalidate_layouts()
        target_size = self.sizeHint().expandedTo(self.minimumSizeHint())
        if current.size().isEmpty():
            current.setSize(target_size)
        target = self._transition_geometry(current, target_size, expanded, previous_expanded)
        if same_state and self._anim is None:
            if not self.isVisible() or not animate or self.geometry() != target:
                self.setGeometry(target)
            self.expandedChanged.emit(expanded)
            return
        if not animate or not self.isVisible() or current.size().isEmpty():
            self.setGeometry(target)
        else:
            animation = QPropertyAnimation(self, b"geometry", self)
            self._anim = animation
            animation.setDuration(170)
            animation.setEasingCurve(QEasingCurve.Type.OutCubic)
            animation.setStartValue(current)
            animation.setEndValue(target)
            animation.finished.connect(lambda a=animation, g=QRect(target), n=serial: self._finish_transition(a, g, n))
            animation.start()
        self.expandedChanged.emit(expanded)

    def _invalidate_layouts(self) -> None:
        self.body.updateGeometry()
        self.updateGeometry()
        for layout in (self.expanded_area.layout(), self.body.layout(), self.layout()):
            if layout is not None:
                layout.invalidate()
                layout.activate()

    def _transition_geometry(
        self, current: QRect, target_size, expanded: bool, previous_expanded: bool | None
    ) -> QRect:
        target = QRect(current.topLeft(), target_size)
        screen = QGuiApplication.screenAt(current.center()) or self.screen() or QGuiApplication.primaryScreen()
        if screen is None:
            return clamp_visible(target)
        available = screen.availableGeometry()
        if expanded:
            self._expand_from_right = current.x() + target.width() > available.right() + 1
            if self._expand_from_right:
                target.moveRight(current.right())
        elif previous_expanded and self._expand_from_right:
            target.moveRight(current.right())
        if target.width() <= available.width():
            target.moveLeft(min(max(target.left(), available.left()), available.right() - target.width() + 1))
        if target.height() <= available.height():
            target.moveTop(min(max(target.top(), available.top()), available.bottom() - target.height() + 1))
        target = clamp_visible(target)
        if not expanded:
            self._expand_from_right = False
        return target

    def _finish_transition(self, animation: QPropertyAnimation, target: QRect, serial: int) -> None:
        if serial != self._transition_serial or self._anim is not animation:
            return
        self.setGeometry(target)
        self._anim = None
        animation.deleteLater()

    def _set_tooltip_text(self, widget: QWidget, text: str) -> None:
        changed = widget.toolTip() != text
        if changed:
            widget.setToolTip(text)
        if widget.accessibleName() != text:
            widget.setAccessibleName(text)
        if widget is self.sleep_button and self._sleep_tooltip_sensor.toolTip() != text:
            self._sleep_tooltip_sensor.setToolTip(text)
        if changed and self._tooltip_popup.isVisible():
            if self._tooltip_hover_widget is widget:
                self._show_tooltip(widget)
            elif widget is self.sleep_button and self._tooltip_hover_widget is self._sleep_tooltip_sensor:
                self._show_tooltip(self._sleep_tooltip_sensor)

    def _begin_tooltip_hover(self, widget: QWidget) -> None:
        if not widget.toolTip() or self._tooltip_hover_widget is widget:
            return
        self._tooltip_leave_timer.stop()
        self._tooltip_timer.stop()
        previous_was_visible = self._tooltip_popup.isVisible()
        self._tooltip_hover_widget = widget
        if previous_was_visible:
            self._show_tooltip(widget)
        else:
            self._tooltip_timer.start()

    def _end_tooltip_hover(self, widget: QWidget) -> None:
        if self._tooltip_hover_widget is not widget:
            return
        self._tooltip_hover_widget = None
        self._tooltip_timer.stop()
        self._tooltip_leave_timer.start(0)

    def _show_hover_tooltip(self) -> None:
        self._show_tooltip(self._tooltip_hover_widget)

    def _show_tooltip(self, widget: QWidget | None) -> None:
        if widget is None or not self.isVisible() or not widget.isVisible() or not widget.toolTip():
            return
        if self._tooltip_popup.text() != widget.toolTip():
            self._tooltip_popup.setText(widget.toolTip())
            self._tooltip_popup.adjustSize()
        cursor = QCursor.pos()
        if not widget.rect().contains(widget.mapFromGlobal(cursor)):
            cursor = widget.mapToGlobal(widget.rect().center())
        screen = QGuiApplication.screenAt(cursor) or widget.screen() or QGuiApplication.primaryScreen()
        position = cursor + QPoint(12, 18)
        if screen is not None:
            available = screen.availableGeometry()
            popup_size = self._tooltip_popup.sizeHint()
            if position.x() + popup_size.width() > available.right() + 1:
                position.setX(cursor.x() - popup_size.width() - 12)
            if position.y() + popup_size.height() > available.bottom() + 1:
                position.setY(cursor.y() - popup_size.height() - 10)
            position.setX(min(max(position.x(), available.left()), available.right() - popup_size.width() + 1))
            position.setY(min(max(position.y(), available.top()), available.bottom() - popup_size.height() + 1))
        self._tooltip_popup.move(position)
        self._tooltip_popup.show()
        self._tooltip_popup.raise_()

    def _dismiss_tooltip_if_left(self) -> None:
        if self._tooltip_hover_widget is None:
            self._tooltip_popup.hide()

    def _dismiss_tooltip(self, *_args) -> None:
        self._tooltip_timer.stop()
        self._tooltip_leave_timer.stop()
        self._tooltip_hover_widget = None
        self._tooltip_popup.hide()

    def toggle_expanded(self) -> None:
        self.set_expanded(not bool(self._expanded))

    def restore_position(self, x: int | None, y: int | None, fallback: QPoint | None = None) -> None:
        if x is None or y is None:
            if fallback is None:
                screen = self.screen() or QGuiApplication.primaryScreen()
                geometry = screen.availableGeometry() if screen else QRect(0, 0, 1280, 720)
                fallback = QPoint(geometry.right() - self.width() - 38, geometry.bottom() - self.height() - 240)
            target = QRect(fallback, self.size())
        else:
            target = QRect(int(x), int(y), self.width(), self.height())
        target = clamp_visible(target)
        screen = QGuiApplication.screenAt(target.center()) or self.screen() or QGuiApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            if target.width() <= available.width():
                target.moveLeft(min(max(target.left(), available.left()), available.right() - target.width() + 1))
            if target.height() <= available.height():
                target.moveTop(min(max(target.top(), available.top()), available.bottom() - target.height() + 1))
        self.setGeometry(target)

    def apply_always_on_top(self, _enabled: bool) -> None:
        self.raise_()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_character_label()
        if self._anim is not None and self._anim.state() == QPropertyAnimation.State.Running:
            return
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

    def _begin_move(self, event) -> None:
        self._move_anchor = event.globalPosition().toPoint()
        self._move_origin = self.pos()

    def _move_from_event(self, event) -> None:
        if self._move_anchor is None or self._move_origin is None:
            return
        delta = event.globalPosition().toPoint() - self._move_anchor
        self.move(clamp_visible(QRect(self._move_origin + delta, self.size())).topLeft())

    def eventFilter(self, watched, event) -> bool:
        if watched in self._tooltip_widgets:
            event_type = event.type()
            if event_type in (QEvent.Type.Enter, QEvent.Type.HoverEnter):
                self._begin_tooltip_hover(watched)
            elif event_type in (QEvent.Type.Leave, QEvent.Type.HoverLeave):
                self._end_tooltip_hover(watched)
            elif event_type in (QEvent.Type.MouseMove, QEvent.Type.HoverMove):
                self._begin_tooltip_hover(watched)
            elif event_type == QEvent.Type.ToolTip:
                if self._tooltip_hover_widget is watched:
                    self._tooltip_timer.stop()
                    self._show_tooltip(watched)
                return True
            elif event_type in (QEvent.Type.Hide, QEvent.Type.MouseButtonPress):
                if self._tooltip_hover_widget is watched:
                    self._dismiss_tooltip()
        if watched in self._drag_widgets:
            if event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                self._begin_move(event)
                return True
            if event.type() == QEvent.Type.MouseMove and self._move_anchor is not None:
                self._move_from_event(event)
                return True
            if event.type() == QEvent.Type.MouseButtonRelease:
                self._move_anchor = None
                self._move_origin = None
                return True
        if watched is self.body:
            if event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                self._begin_move(event)
                return True
            if event.type() == QEvent.Type.MouseMove and self._move_anchor is not None and self._move_origin is not None:
                self._move_from_event(event)
                return True
            if event.type() == QEvent.Type.MouseButtonRelease:
                self._move_anchor = None
                self._move_origin = None
                return True
        return super().eventFilter(watched, event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._move_anchor is not None and self._move_origin is not None:
            self._move_from_event(event)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._move_anchor = None
        self._move_origin = None
        super().mouseReleaseEvent(event)

    def hideEvent(self, event) -> None:
        self._dismiss_tooltip()
        super().hideEvent(event)

    def contextMenuEvent(self, event) -> None:
        menu = QMenu(self)
        menu.setStyleSheet("QMenu { background-color: #FFFEFF; border: 1px solid #E8E3EE; border-radius: 12px; padding: 6px; } QMenu::item { padding: 8px 18px; border-radius: 8px; color: #514A62; } QMenu::item:selected { background-color: #F0EBF8; }")
        hide = menu.addAction("컨트롤러 숨기기")
        chosen = menu.exec(event.globalPos())
        if chosen is hide:
            self.hideRequested.emit()
