from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from desktop_pet.config import DEFAULTS, SettingsStore


class SettingsTests(unittest.TestCase):
    def test_always_on_top_defaults_true_but_preserves_explicit_choice(self) -> None:
        self.assertTrue(DEFAULTS["always_on_top"])
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "settings.json"
            path.write_text('{"always_on_top": false}', encoding="utf-8")
            self.assertFalse(SettingsStore(path).load()["always_on_top"])

    def test_atomic_round_trip_and_bounds(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            store = SettingsStore(Path(temp) / "settings.json")
            data = dict(DEFAULTS)
            data.update({"pet_x": -1800, "pet_width": 900, "animation_speed": 5.0})
            store.save(data)
            result = store.load()
            self.assertEqual(result["pet_x"], -1800)
            self.assertEqual(result["pet_width"], 720)
            self.assertEqual(result["animation_speed"], 4.0)

    def test_damaged_json_keeps_a_backup_and_starts_with_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "settings.json"
            path.write_text("{broken", encoding="utf-8")
            result = SettingsStore(path)
            values = result.load()
            self.assertEqual(values, DEFAULTS)
            self.assertTrue(result.errors)
            backups = list(Path(temp).glob("settings.json.corrupt-*"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_text(encoding="utf-8"), "{broken")


if __name__ == "__main__":
    unittest.main()
