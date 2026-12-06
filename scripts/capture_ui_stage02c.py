from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QHelpEvent
from PySide6.QtWidgets import QApplication, QWidget

from desktop_pet.character import scan_characters
from desktop_pet.controller import FloatingController
from desktop_pet.manager_window import ManagerWindow
from desktop_pet.quick_menu import PetQuickMenu
from desktop_pet.state import AppSnapshot
from desktop_pet.ui_theme import configure_app_font


OUTPUT = ROOT / "artifacts" / "stage-02c"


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
    snapshot = AppSnapshot(
        character=character,
        characters=tuple(sorted(characters.values(), key=lambda item: item.name.casefold())),
        pet_visible=True,
        controller_visible=False,
        always_on_top=True,
        sleeping=False,
        pet_width=168,
        animations_enabled=True,
        animation_speed=1.0,
        global_hotkey="Ctrl+Alt+P",
        current_animation=character.default_animation,
        controller_temporarily_hidden=True,
    )
    OUTPUT.mkdir(parents=True, exist_ok=True)
    manager = ManagerWindow(snapshot)
    manager.show()
    app.processEvents()
    for page in manager.page_names():
        manager.open_page(page)
        app.processEvents()
        if page == "pets":
            manager._relayout_library()
        save_widget(manager, f"manager-{page}.png")

    controller = FloatingController(expanded=False, always_on_top=True)
    controller.set_character_name(character.name)
    controller.set_pet_width(snapshot.pet_width)
    controller.set_sleep_available("sleep" in character.triggers and "wake" in character.triggers)
    controller.set_sleeping(snapshot.sleeping)
    controller.set_always_on_top(snapshot.always_on_top)
    controller.show()
    app.processEvents()
    controller.set_expanded(False, animate=False)
    app.processEvents()
    save_widget(controller, "controller-collapsed.png")
    controller.set_expanded(True, animate=False)
    app.processEvents()
    save_widget(controller, "controller-expanded.png")

    button = controller.top_button
    local = button.rect().center()
    QApplication.sendEvent(button, QHelpEvent(QEvent.Type.ToolTip, local, button.mapToGlobal(local)))
    app.processEvents()
    tooltip = next(
        (widget for widget in app.topLevelWidgets()
         if widget.objectName() == "qtooltip_label" and widget.isVisible()),
        None,
    )
    if tooltip is None:
        raise RuntimeError("Qt 툴팁 캡처를 찾지 못했습니다.")
    save_widget(tooltip, "controller-tooltip.png")
    controller._dismiss_tooltip()

    manager.open_page("overview")
    menu = PetQuickMenu(manager)
    menu.show_for(snapshot, QPoint(60, 60))
    app.processEvents()
    save_widget(menu, "quick-menu.png")
    menu.close()
    controller.close()
    manager.shutdown()
    app.processEvents()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
