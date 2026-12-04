from __future__ import annotations

import json
import os
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from .identity import APP_NAME

APP_DIR_NAME = APP_NAME
APP_DATA_DIR = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / APP_DIR_NAME
SETTINGS_PATH = APP_DATA_DIR / "settings.json"

DEFAULTS: dict[str, Any] = {
    "schema_version": 1,
    "pet_x": None,
    "pet_y": None,
    "pet_width": 168,
    "character_id": "",
    "pet_visible": True,
    "controller_x": None,
    "controller_y": None,
    "controller_visible": True,
    "controller_expanded": False,
    "always_on_top": True,
    "global_hotkey": "Ctrl+Alt+P",
    "animation_speed": 1.0,
    "animations_enabled": True,
}


def _coerce(value: dict[str, Any]) -> dict[str, Any]:
    result = dict(DEFAULTS)
    for key in DEFAULTS:
        if key in value:
            result[key] = value[key]
    result["schema_version"] = 1
    for key in ("pet_x", "pet_y", "controller_x", "controller_y"):
        if result[key] is not None:
            result[key] = max(-100000, min(100000, int(result[key])))
    result["pet_width"] = max(64, min(720, int(result["pet_width"])))
    result["character_id"] = str(result["character_id"])[:96]
    result["pet_visible"] = bool(result["pet_visible"])
    result["controller_visible"] = bool(result["controller_visible"])
    result["controller_expanded"] = bool(result["controller_expanded"])
    result["always_on_top"] = bool(result["always_on_top"])
    result["animations_enabled"] = bool(result["animations_enabled"])
    result["global_hotkey"] = str(result["global_hotkey"])[:64]
    speed = float(result["animation_speed"])
    result["animation_speed"] = max(0.1, min(4.0, speed))
    return result


class SettingsStore:
    """Stores user state as atomic JSON under the current Windows user's roaming data."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or SETTINGS_PATH
        self.errors: list[str] = []

    def load(self) -> dict[str, Any]:
        self.errors.clear()
        if not self.path.exists():
            return dict(DEFAULTS)
        try:
            if self.path.stat().st_size > 128 * 1024:
                raise ValueError("설정 파일이 너무 큽니다.")
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("설정 루트는 JSON 객체여야 합니다.")
            return _coerce(payload)
        except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
            self.errors.append(f"설정을 읽지 못했습니다. 기본값으로 시작합니다: {exc}")
            self._preserve_corrupt_file()
            return dict(DEFAULTS)

    def save(self, values: dict[str, Any]) -> None:
        clean = _coerce(values)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(prefix=".settings-", suffix=".tmp", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
                json.dump(clean, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp_name, self.path)
        except Exception:
            try:
                os.unlink(temp_name)
            except OSError:
                pass
            raise

    def _preserve_corrupt_file(self) -> None:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = self.path.with_name(f"{self.path.name}.corrupt-{stamp}")
        try:
            shutil.copy2(self.path, backup)
        except OSError as exc:
            self.errors.append(f"손상된 설정을 백업하지 못했습니다: {exc}")
