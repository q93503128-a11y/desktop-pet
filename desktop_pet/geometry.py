from __future__ import annotations

from PySide6.QtCore import QRect
from PySide6.QtGui import QGuiApplication


def clamp_visible(rect: QRect, visible: int = 48) -> QRect:
    """Keep at least a small part of a floating window on one real screen."""
    screens = QGuiApplication.screens()
    if not screens:
        return rect
    candidates = [screen.geometry() for screen in screens]
    best = max(candidates, key=lambda screen: _intersection_area(rect, screen))
    area = _intersection_area(rect, best)
    if area >= min(visible, rect.width()) * min(visible, rect.height()):
        return rect
    visible_x = min(visible, rect.width(), best.width())
    visible_y = min(visible, rect.height(), best.height())
    x = min(max(rect.x(), best.left() - rect.width() + visible_x), best.right() - visible_x + 1)
    y = min(max(rect.y(), best.top() - rect.height() + visible_y), best.bottom() - visible_y + 1)
    return QRect(x, y, rect.width(), rect.height())


def _intersection_area(left: QRect, right: QRect) -> int:
    overlap = left.intersected(right)
    return max(0, overlap.width()) * max(0, overlap.height())
