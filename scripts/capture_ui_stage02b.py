from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication

from desktop_pet.character import scan_characters
from desktop_pet.controller import FloatingController
from desktop_pet.manager_window import ManagerWindow
from desktop_pet.quick_menu import PetQuickMenu
from desktop_pet.state import AppSnapshot
from desktop_pet.ui_theme import configure_app_font


OUTPUT = ROOT / "artifacts" / "stage-02b"


def main() -> int:
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    configure_app_font(app)
    characters, errors = scan_characters(ROOT / "assets" / "characters")
    if not characters:
        raise RuntimeError(f"캡처할 캐릭터가 없습니다: {errors}")
    character = next(iter(characters.values()))
    snapshot = AppSnapshot(
        character=character,
        characters=tuple(sorted(characters.values(), key=lambda item: item.name.casefold())),
        pet_visible=True,
        controller_visible=True,
        always_on_top=True,
        sleeping=False,
        pet_width=168,
        animations_enabled=True,
        animation_speed=1.0,
        global_hotkey="Ctrl+Alt+P",
        current_animation=character.default_animation,
    )
    OUTPUT.mkdir(parents=True, exist_ok=True)
    window = ManagerWindow(snapshot)
    window.show()
    app.processEvents()
    for page in window.page_names():
        window.open_page(page)
        app.processEvents()
        image = window.grab().toImage()
        target = OUTPUT / f"{page}.png"
        if image.isNull() or not image.save(str(target), "PNG"):
            raise RuntimeError(f"화면 캡처 저장 실패: {target.name}")

    controller = FloatingController(expanded=False, always_on_top=True)
    controller.set_character_name(character.name)
    controller.set_pet_width(snapshot.pet_width)
    controller.set_sleep_available("sleep" in character.triggers and "wake" in character.triggers)
    controller.set_sleeping(snapshot.sleeping)
    controller.set_always_on_top(snapshot.always_on_top)
    controller.show()
    app.processEvents()
    for expanded, name in ((False, "controller-collapsed.png"), (True, "controller-expanded.png")):
        controller.set_expanded(expanded, animate=False)
        app.processEvents()
        image = controller.grab().toImage()
        target = OUTPUT / name
        print(f"{name}: visible={controller.isVisible()} size={controller.size().toTuple()} null={image.isNull()}")
        if image.isNull() or not image.save(str(target), "PNG"):
            raise RuntimeError(f"컨트롤러 캡처 저장 실패: {target.name}")

    menu = PetQuickMenu(window)
    menu.show_for(snapshot, QPoint(60, 60))
    app.processEvents()
    image = menu.grab().toImage()
    target = OUTPUT / "quick-menu.png"
    if image.isNull() or not image.save(str(target), "PNG"):
        raise RuntimeError(f"퀵 메뉴 캡처 저장 실패: {target.name}")
    menu.close()
    controller.close()
    window.shutdown()
    app.processEvents()
    for path in sorted(OUTPUT.glob("*.png")):
        print(f"{path.name}\t{path.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
