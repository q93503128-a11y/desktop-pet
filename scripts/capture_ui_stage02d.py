from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from desktop_pet.character import scan_characters
from desktop_pet.controller import FloatingController
from desktop_pet.ui_theme import configure_app_font


OUTPUT = ROOT / "artifacts" / "stage-02d"


def save_widget(widget: QWidget, name: str) -> Path:
    image = widget.grab().toImage()
    target = OUTPUT / name
    if image.isNull() or not image.save(str(target), "PNG"):
        raise RuntimeError(f"화면 캡처 저장 실패: {target.name}")
    print(f"{name}: {image.width()}x{image.height()}, {target.stat().st_size} bytes")
    return target


def main() -> int:
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    configure_app_font(app)
    characters, errors = scan_characters(ROOT / "assets" / "characters")
    if not characters:
        raise RuntimeError(f"캡처할 캐릭터가 없습니다: {errors}")
    character = next(iter(characters.values()))
    OUTPUT.mkdir(parents=True, exist_ok=True)

    controller = FloatingController(expanded=False, always_on_top=True)
    controller.set_character_name(character.name)
    controller.set_pet_width(character.default_size)
    controller.set_sleep_available("sleep" in character.triggers and "wake" in character.triggers)
    controller.set_sleeping(False)
    controller.show()
    app.processEvents()
    controller.set_expanded(False, animate=False)
    app.processEvents()
    save_widget(controller, "controller-collapsed.png")

    controller.set_expanded(True, animate=False)
    controller.set_always_on_top(True)
    app.processEvents()
    save_widget(controller, "controller-expanded.png")

    button = controller.top_button
    QTest.mouseMove(button, button.rect().center(), delay=10)
    QTest.qWait(540)
    app.processEvents()
    if not controller._tooltip_popup.isVisible():
        raise RuntimeError("마우스 이동 경로에서 툴팁이 표시되지 않았습니다.")
    save_widget(controller, "controller-hovered.png")
    save_widget(controller._tooltip_popup, "controller-tooltip.png")

    controller.set_always_on_top(False)
    app.processEvents()
    save_widget(controller, "controller-checked-off.png")
    controller.close()
    app.processEvents()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
