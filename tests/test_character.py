from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PySide6.QtGui import QImage

from desktop_pet.character import CharacterError, load_character, load_image


class CharacterManifestTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "test_mote"
        self.root.mkdir()
        image = QImage(4, 5, QImage.Format.Format_ARGB32)
        image.fill(0)
        image.save(str(self.root / "frame.png"), "PNG")
        self.data = {
            "schema_version": 1,
            "id": "test_mote",
            "name": "Test Mote",
            "default_size": 144,
            "default_animation": "resting_pose",
            "animations": {
                "resting_pose": {
                    "playback": "ping_pong",
                    "frames": [{"src": "frame.png", "duration_ms": 120}],
                },
                "a_new_name": {
                    "playback": "once",
                    "frames": [{"src": "frame.png", "duration_ms": 50}],
                },
            },
            "triggers": {
                "custom_event_name": {
                    "animation": "a_new_name",
                    "priority": 40,
                    "when": {"pet_visible": True},
                }
            },
        }
        self.path = self.root / "character.json"

    def tearDown(self) -> None:
        self.temp.cleanup()

    def write_manifest(self) -> None:
        self.path.write_text(json.dumps(self.data), encoding="utf-8")

    def test_loads_user_named_animations_and_data_only_conditions(self) -> None:
        self.write_manifest()
        character = load_character(self.path)
        self.assertIn("a_new_name", character.animations)
        self.assertEqual(character.animations["resting_pose"].mode, "ping_pong")
        self.assertEqual(character.animations["resting_pose"].frames[0].duration_ms, 120)
        self.assertEqual(character.triggers["custom_event_name"].when, {"pet_visible": True})

    def test_path_traversal_is_rejected(self) -> None:
        self.data["animations"]["resting_pose"]["frames"][0]["src"] = "../outside.png"
        self.write_manifest()
        with self.assertRaisesRegex(CharacterError, "바깥 경로"):
            load_character(self.path)

    def test_missing_image_is_rejected(self) -> None:
        self.data["animations"]["resting_pose"]["frames"][0]["src"] = "missing.png"
        self.write_manifest()
        with self.assertRaises((CharacterError, FileNotFoundError)):
            load_character(self.path)

    def test_malformed_json_is_reported(self) -> None:
        self.path.write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(CharacterError, "JSON을 읽지 못했습니다"):
            load_character(self.path)

    def test_external_images_decode_and_cache(self) -> None:
        self.write_manifest()
        character = load_character(self.path)
        frame = character.animations["resting_pose"].frames[0]
        self.assertFalse(load_image(str(frame.path)).isNull())
        self.assertIs(load_image(str(frame.path)), load_image(str(frame.path)))

    def test_webp_frames_are_supported(self) -> None:
        path = self.root / "frame.webp"
        image = QImage(8, 6, QImage.Format.Format_ARGB32)
        image.fill(0)
        self.assertTrue(image.save(str(path), "WEBP"))
        self.assertFalse(load_image(str(path)).isNull())


if __name__ == "__main__":
    unittest.main()
