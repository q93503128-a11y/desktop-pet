from __future__ import annotations

import unittest
from pathlib import Path

from desktop_pet.animation import AnimationPlayer
from desktop_pet.character import load_character


class AnimationPlayerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.character = load_character(
            Path(__file__).resolve().parents[1] / "assets" / "characters" / "orbit_mote" / "character.json"
        )

    def test_ping_pong_animation_reverses_without_fixed_frame_count(self) -> None:
        player = AnimationPlayer(self.character)
        player.play("sleep", force=True)
        player._timer.stop()
        sequence = [player._index]
        for _ in range(6):
            player._advance()
            player._timer.stop()
            sequence.append(player._index)
        self.assertEqual(sequence, [0, 1, 2, 1, 0, 1, 2])

    def test_one_shot_emits_completion_after_last_frame(self) -> None:
        player = AnimationPlayer(self.character)
        finished: list[str] = []
        player.finished.connect(finished.append)
        player.play("click", force=True)
        player._timer.stop()
        for _ in range(len(self.character.animations["click"].frames) - 1):
            player._advance()
            player._timer.stop()
        self.assertEqual(finished, [])
        player._advance()
        self.assertEqual(finished, ["click"])
        player._timer.stop()

    def test_speed_and_pause_resume(self) -> None:
        player = AnimationPlayer(self.character)
        player.play("idle", force=True)
        player.set_speed(2.0)
        self.assertEqual(player._scaled_duration(240), 120)
        player.pause()
        self.assertTrue(player.is_paused)
        player.resume()
        self.assertFalse(player.is_paused)
        player._timer.stop()


if __name__ == "__main__":
    unittest.main()
