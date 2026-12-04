from __future__ import annotations

from pathlib import Path
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPen, QPolygonF

ROOT = Path(__file__).resolve().parents[1] / "assets" / "characters" / "orbit_mote"
SIZE = 192


def draw_frame(path: Path, pose: str, amount: float) -> None:
    image = QImage(SIZE, 208, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    bob = round(math.sin(amount * math.tau) * 3) if pose == "idle" else 0
    squash = 0.90 if pose == "click" and amount in (0.33, 0.67) else 1.0
    halo = 0 if pose == "idle" else round(5 + 4 * math.sin(amount * math.tau))
    center_y = 110 + bob

    # Soft aura and the tiny orbit marks make each temporary pose easy to distinguish.
    painter.setPen(QPen(QColor(115, 225, 176, 72 if pose in ("hover", "sleep") else 35), 2))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawEllipse(QRectF(32 - halo, 40 - halo + bob, 128 + halo * 2, 138 + halo * 2))

    if pose == "drag":
        for index in range(3):
            offset = (amount * 28 + index * 19) % 42
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(123, 215, 180, 155 - index * 38))
            painter.drawEllipse(QRectF(28 - offset, 146 + index * 10, 7, 7))

    # Tapered ears and small side fins use only shapes drawn in this file.
    painter.setPen(QPen(QColor("#205348"), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    painter.setBrush(QColor("#8ce7b4"))
    painter.drawPolygon(QPolygonF([QPointF(57, 72 + bob), QPointF(60, 43 + bob), QPointF(81, 64 + bob)]))
    painter.drawPolygon(QPolygonF([QPointF(112, 64 + bob), QPointF(137, 43 + bob), QPointF(134, 77 + bob)]))

    body_height = 104 * squash
    body_top = center_y - body_height / 2 + 4
    body = QRectF(49, body_top, 94, body_height)
    gradient = QLinearGradient(body.topLeft(), body.bottomRight())
    gradient.setColorAt(0.0, QColor("#9af2c5"))
    gradient.setColorAt(0.55, QColor("#4ebd9a"))
    gradient.setColorAt(1.0, QColor("#287d78"))
    painter.setPen(QPen(QColor("#1e544e"), 6))
    painter.setBrush(gradient)
    painter.drawRoundedRect(body, 42, 42)

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#55cba0"))
    painter.drawEllipse(QRectF(34, 114 + bob, 31, 22))
    painter.drawEllipse(QRectF(127, 114 + bob, 31, 22))
    painter.setBrush(QColor("#276f68"))
    painter.drawRoundedRect(QRectF(61, 151 + bob, 30, 21), 10, 10)
    painter.drawRoundedRect(QRectF(101, 151 + bob, 30, 21), 10, 10)

    eye_y = body_top + body_height * 0.38
    if pose == "sleep":
        painter.setPen(QPen(QColor("#194540"), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(70, eye_y), QPointF(82, eye_y + 1))
        painter.drawLine(QPointF(110, eye_y), QPointF(122, eye_y + 1))
        painter.drawArc(QRectF(79, eye_y + 17, 34, 17), 205 * 16, 125 * 16)
        painter.setPen(QPen(QColor("#90f0c2"), 3))
        z_y = 57 - amount * 7
        painter.drawLine(QPointF(133, z_y), QPointF(143, z_y))
        painter.drawLine(QPointF(143, z_y), QPointF(133, z_y + 12))
        painter.drawLine(QPointF(133, z_y + 12), QPointF(143, z_y + 12))
        painter.drawLine(QPointF(149, z_y - 15), QPointF(158, z_y - 15))
        painter.drawLine(QPointF(158, z_y - 15), QPointF(149, z_y - 5))
        painter.drawLine(QPointF(149, z_y - 5), QPointF(158, z_y - 5))
    else:
        eye_scale = 1.35 if pose == "hover" or (pose == "click" and amount == 0.0) else 1.0
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#173d3d"))
        painter.drawEllipse(QRectF(68, eye_y - 7, 15 * eye_scale, 22 * eye_scale))
        painter.drawEllipse(QRectF(109, eye_y - 7, 15 * eye_scale, 22 * eye_scale))
        painter.setBrush(QColor(245, 255, 250, 220))
        painter.drawEllipse(QRectF(71, eye_y - 2, 5, 6))
        painter.drawEllipse(QRectF(112, eye_y - 2, 5, 6))
        painter.setPen(QPen(QColor("#164947"), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(QRectF(81, eye_y + 19, 31, 18), 205 * 16, 125 * 16)

    if pose == "hover":
        painter.setPen(QPen(QColor("#d1ffe1"), 4))
        painter.drawPoint(QPointF(39, 77 + (amount * 10)))
        painter.drawPoint(QPointF(151, 112 - (amount * 8)))
        painter.drawPoint(QPointF(73, 25 + (amount * 6)))

    if pose == "click":
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#ffe49d"))
        painter.drawEllipse(QRectF(149, 76 - amount * 12, 8, 8))

    painter.end()
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(str(path), "PNG", 5)


def main() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    poses = {
        "idle": 4,
        "hover": 4,
        "drag": 3,
        "click": 4,
        "sleep": 3,
    }
    for pose, count in poses.items():
        for index in range(count):
            draw_frame(ROOT / f"{pose}_{index:02}.png", pose, index / count)
    (ROOT / "idle_00.png").replace(ROOT / "preview.png")
    draw_frame(ROOT / "idle_00.png", "idle", 0)
    print(f"Created {sum(poses.values()) + 1} temporary PNGs under {ROOT}")


if __name__ == "__main__":
    main()
