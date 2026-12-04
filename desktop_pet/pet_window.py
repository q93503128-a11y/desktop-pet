from __future__ import annotations

import logging

from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QContextMenuEvent, QImage, QMouseEvent, QPainter
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from .geometry import clamp_visible
from .identity import APP_NAME

log = logging.getLogger(__name__)


class PetWindow(QWidget):
    positionChanged = Signal(int, int)
    widthChanged = Signal(int)
    triggerRequested = Signal(str)
    showControllerRequested = Signal()
    hideRequested = Signal()
    quitRequested = Signal()

    def __init__(self, always_on_top: bool = True) -> None:
        flags = Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        flags |= Qt.WindowType.WindowDoesNotAcceptFocus
        if always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        super().__init__(None, flags)
        self.setObjectName("PetWindow")
        self.setWindowTitle(f"{APP_NAME} Pet")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAutoFillBackground(False)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._frame: QImage | None = None
        self._drag_anchor: QPoint | None = None
        self._drag_origin: QPoint | None = None
        self._dragged = False
        self._resizing = False

    def set_frame(self, frame: QImage) -> None:
        had_frame = self._frame is not None
        self._frame = frame
        if not had_frame and frame is not None and not frame.isNull() and self.width() > 0:
            height = max(64, round(self.width() * frame.height() / max(1, frame.width())))
            self.resize(self.width(), height)
            self._constrain()
        self.update()

    def set_width(self, width: int, persist: bool = True) -> None:
        width = max(64, min(720, int(width)))
        if self._frame is not None and not self._frame.isNull():
            ratio = self._frame.height() / max(1, self._frame.width())
        else:
            ratio = 1.0
        height = max(64, round(width * ratio))
        if self.width() == width and self.height() == height:
            return
        self.resize(width, height)
        self._constrain()
        if persist:
            self.widthChanged.emit(width)

    def apply_always_on_top(self, enabled: bool) -> None:
        was_visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, enabled)
        if was_visible:
            self.show()

    def restore_position(self, x: int | None, y: int | None, fallback: QPoint | None = None) -> None:
        if x is None or y is None:
            if fallback is None:
                screen = QApplication.primaryScreen()
                geometry = screen.availableGeometry() if screen else QRect(0, 0, 1280, 720)
                fallback = QPoint(geometry.right() - self.width() - 48, geometry.bottom() - self.height() - 72)
            target = QRect(fallback, self.size())
        else:
            target = QRect(int(x), int(y), self.width(), self.height())
        self.setGeometry(clamp_visible(target))

    def _constrain(self) -> None:
        self.setGeometry(clamp_visible(self.geometry()))

    def paintEvent(self, _event) -> None:
        if self._frame is None or self._frame.isNull():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawImage(self.rect(), self._frame)
        painter.end()

    def enterEvent(self, event) -> None:
        self.triggerRequested.emit("mouse_enter")
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        if self._drag_anchor is None:
            self.triggerRequested.emit("mouse_leave")
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return
        self._drag_anchor = event.globalPosition().toPoint()
        self._drag_origin = self.pos()
        self._dragged = False
        self._resizing = (
            event.position().x() >= self.width() - 24
            and event.position().y() >= self.height() - 24
        )
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_anchor is None or self._drag_origin is None:
            super().mouseMoveEvent(event)
            return
        current = event.globalPosition().toPoint()
        delta = current - self._drag_anchor
        if not self._dragged and delta.manhattanLength() < QApplication.startDragDistance():
            event.accept()
            return
        self._dragged = True
        if self._resizing:
            ratio = self.height() / max(1, self.width())
            new_width = max(64, min(720, self.width() + delta.x() + delta.y() / max(0.5, ratio)))
            self.set_width(round(new_width))
            self._drag_anchor = current
        else:
            self.move(clamp_visible(QRect(self._drag_origin + delta, self.size())).topLeft())
            self.positionChanged.emit(self.x(), self.y())
        self.triggerRequested.emit("drag")
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            super().mouseReleaseEvent(event)
            return
        was_dragged = self._dragged
        self._drag_anchor = None
        self._drag_origin = None
        self._resizing = False
        if was_dragged:
            self.triggerRequested.emit("mouse_enter" if self.rect().contains(self.mapFromGlobal(event.globalPosition().toPoint())) else "mouse_leave")
        else:
            self.triggerRequested.emit("click")
        event.accept()

    def moveEvent(self, event) -> None:
        super().moveEvent(event)
        self.positionChanged.emit(self.x(), self.y())

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:
        menu = QMenu(self)
        show_controller = menu.addAction("컨트롤러 표시")
        hide_pet = menu.addAction("펫 숨기기")
        menu.addSeparator()
        quit_action = menu.addAction("프로그램 종료")
        chosen = menu.exec(event.globalPos())
        if chosen is show_controller:
            self.showControllerRequested.emit()
        elif chosen is hide_pet:
            self.hideRequested.emit()
        elif chosen is quit_action:
            self.quitRequested.emit()
