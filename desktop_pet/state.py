from __future__ import annotations

from dataclasses import dataclass

from .character import Character


@dataclass(frozen=True, slots=True)
class AppSnapshot:
    """Read-only state passed from the application service to UI surfaces."""

    character: Character
    characters: tuple[Character, ...]
    pet_visible: bool
    controller_visible: bool
    always_on_top: bool
    sleeping: bool
    pet_width: int
    animations_enabled: bool
    animation_speed: float
    global_hotkey: str
    current_animation: str
    controller_temporarily_hidden: bool = False
