from __future__ import annotations

from pathlib import Path
import os

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer


ROOT = Path(__file__).resolve().parents[1]
ICON_DIR = ROOT / "assets" / "ui" / "icons"
_FONT_REGISTERED = False


def configure_app_font(application) -> str:
    """Register the installed Windows Korean font so Qt styles render Korean reliably."""
    global _FONT_REGISTERED
    windows_dir = Path(os.environ.get("WINDIR", r"C:\Windows"))
    regular = windows_dir / "Fonts" / "malgun.ttf"
    bold = windows_dir / "Fonts" / "malgunbd.ttf"
    if not _FONT_REGISTERED and regular.is_file():
        font_id = QFontDatabase.addApplicationFont(str(regular))
        if font_id >= 0:
            _FONT_REGISTERED = True
            if bold.is_file():
                QFontDatabase.addApplicationFont(str(bold))
    if _FONT_REGISTERED:
        family = "Malgun Gothic"
    else:
        families = set(QFontDatabase.families())
        family = next((name for name in ("Segoe UI Variable", "Segoe UI", "Malgun Gothic") if name in families), "Sans Serif")
    application.setFont(QFont(family, 10))
    return family

COLORS = {
    "canvas": "#F7F5FA",
    "canvas_soft": "#FBFAFE",
    "surface": "#FFFFFF",
    "surface_glass": "rgba(255, 255, 255, 228)",
    "surface_muted": "#F4F1F8",
    "surface_lilac": "#F0EBF8",
    "ink": "#39364A",
    "ink_soft": "#625E70",
    "muted": "#756E80",
    "faint": "#AAA4B4",
    "line": "#E8E3EE",
    "lilac": "#9A86C3",
    "lilac_strong": "#806AA9",
    "rose": "#DCAABC",
    "mint": "#78BDA1",
    "danger": "#BD6F7D",
}


def icon(name: str, color: str = COLORS["ink_soft"], size: int = 20) -> QIcon:
    """Render a local Lucide SVG with an explicit stroke color."""
    path = ICON_DIR / f"{name}.svg"
    if not path.is_file():
        return QIcon()
    source = path.read_text(encoding="utf-8")
    source = source.replace("currentColor", color)
    renderer = QSvgRenderer(QByteArray(source.encode("utf-8")))
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter)
    painter.end()
    return QIcon(pixmap)


APP_STYLESHEET = """
QWidget { font-family: "Malgun Gothic"; }
QWidget#ManagerWindow, QWidget#ManagerContent, QDialog#ManagerWindow { background-color: #F7F5FA; color: #39364A; }
QLabel { color: #39364A; }
QLabel[role="muted"] { color: #756E80; }
QFrame[role="card"] { background-color: #FFFEFF; border: 1px solid #DED7E7; border-radius: 20px; }
QFrame[role="softCard"] { background-color: #F1EDF5; border: 1px solid #DCD4E5; border-radius: 16px; }
QPushButton, QToolButton { color: #514A62; background-color: #FFFFFF; border: 1px solid #E4DEEB; border-radius: 13px; padding: 9px 13px; min-height: 20px; }
QPushButton:hover, QToolButton:hover { background-color: #F3EFF9; border-color: #D8CDE9; }
QPushButton:pressed, QToolButton:pressed { background-color: #E8E0F2; }
QPushButton:focus, QToolButton:focus { border: 1px solid #9A86C3; }
QPushButton:checked, QToolButton:checked { color: #6D588F; background-color: #F0EBF8; border-color: #CFC1E4; }
QPushButton:disabled, QToolButton:disabled { color: #9C96A5; background-color: #F4F2F6; border-color: #E9E6ED; }
QPushButton[role="primary"] { color: white; background-color: #806AA9; border-color: #806AA9; font-weight: 600; }
QPushButton[role="primary"]:hover { background-color: #725C9B; border-color: #725C9B; }
QPushButton[role="primary"]:disabled { color: #9C96A5; background-color: #F4F2F6; border-color: #E9E6ED; }
QPushButton[role="quiet"] { color: #625E70; background-color: transparent; border-color: transparent; text-align: left; padding-left: 14px; padding-right: 8px; min-height: 40px; }
QPushButton[role="quiet"]:hover { color: #514A62; background-color: #F4F0F8; border-color: #E8E0F0; }
QPushButton[role="quiet"]:checked { color: #624B89; background-color: #ECE5F4; border-color: #DDD2EB; }
QPushButton[role="danger"] { color: #A95E6D; background-color: #FBF1F3; border-color: #F1DCE1; }
QLineEdit, QComboBox, QDoubleSpinBox, QSpinBox, QKeySequenceEdit, QTableWidget, QListWidget {
  color: #39364A; background-color: #FFFFFF; border: 1px solid #E5DFEB; border-radius: 11px; padding: 8px 10px; selection-background-color: #EAE2F5;
}
QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus, QKeySequenceEdit:focus, QListWidget:focus { border: 1px solid #9A86C3; }
QCheckBox { spacing: 10px; color: #514A62; }
QSlider::groove:horizontal { height: 4px; border-radius: 2px; background-color: #E5DFEB; }
QSlider::sub-page:horizontal { background-color: #9A86C3; border-radius: 2px; }
QSlider::handle:horizontal { width: 14px; margin: -6px 0; border-radius: 7px; background-color: white; border: 1px solid #B6A6CE; }
QScrollArea { border: none; background-color: transparent; }
QScrollBar:vertical { width: 9px; background-color: transparent; margin: 4px 2px; }
QScrollBar::handle:vertical { background-color: #D7D0E0; border-radius: 4px; min-height: 24px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QListWidget::item { padding: 9px 8px; border-radius: 10px; }
QListWidget::item:selected { background-color: #F0EBF8; color: #6D588F; }
QTableWidget { gridline-color: #EEEAF2; }
QHeaderView::section { color: #827C8F; background-color: #FAF8FC; border: none; padding: 8px; }
QToolTip { color: #39364A; background-color: #FFFFFF; border: 1px solid #E1DBE8; padding: 6px 8px; border-radius: 8px; }
"""
