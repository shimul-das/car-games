"""Automated unit and headless rendering smoke tests for the 3-lane car game."""

from __future__ import annotations

import os
import random
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from game_logic import (
    BASE_ROAD_SPEED,
    LANE_CENTERS,
    LANE_COUNT,
    ROAD_LEFT,
    ROAD_RIGHT,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    EnemyCar,
    GameState,
    load_high_score,
    save_high_score,
)
from main import CarGameRenderer
from sounds import SoundManager


class CarGameTests(unittest.TestCase):
    def test_three_lanes_and_lane_changing(self) -> None:
        self.assertEqual(LANE_COUNT, 3)
        self.assertEqual(len(LANE_CENTERS), 3)

        state = GameState(rng=random.Random(1))
        state.start_new_game()
        self.assertEqual(state.player.lane, 1)
        self.assertAlmostEqual(state.player.x, LANE_CENTERS[1])

        self.assertTrue(state.player.move_left())
        self.assertEqual(state.player.lane, 0)
        self.assertFalse(state.player.move_left())  # Clamped at leftmost lane

        for _ in range(30):
            state.player.update(1 / 60)
        self.assertAlmostEqual(state.player.x, LANE_CENTERS[0], delta=1.0)

        self.assertTrue(state.player.move_right())
        self.assertTrue(state.player.move_right())
        self.assertEqual(state.player.lane, 2)
        self.assertFalse(state.player.move_right())  # Clamped at rightmost lane

    def test_collision_triggers_game_over_and_particles(self) -> None:
        state = GameState(rng=random.Random(2))
        state.start_new_game()
        state.enemies.append(
            EnemyCar(
                lane=1,
                x=float(LANE_CENTERS[1]),
                y=state.player.y,
                width=52,
                height=92,
                kind="sedan",
                color=(52, 152, 219),
                speed_factor=0.65,
            )
        )
        state.update(1 / 60)
        self.assertEqual(state.status, "game_over")
        self.assertIn("crash", state.events)
        self.assertGreater(len(state.particles), 0)

    def test_speed_and_level_increase_gradually(self) -> None:
        state = GameState(rng=random.Random(3))
        state.start_new_game()
        initial_speed = state.road_speed
        self.assertEqual(initial_speed, BASE_ROAD_SPEED)
        self.assertEqual(state.level, 1)

        # Simulate safe driving by keeping enemies cleared
        for _ in range(60 * 22):  # 22 seconds of gameplay
            state.enemies.clear()
            state.update(1 / 60)

        self.assertGreater(state.road_speed, initial_speed)
        self.assertGreater(state.level, 1)

    def test_scenery_and_pedestrians_stay_off_road(self) -> None:
        state = GameState(rng=random.Random(4))
        self.assertGreater(len(state.scenery), 0)
        self.assertGreater(len(state.pedestrians), 0)
        for obj in state.scenery:
            self.assertTrue(obj.x < ROAD_LEFT or obj.x > ROAD_RIGHT)
        for ped in state.pedestrians:
            self.assertTrue(ped.x < ROAD_LEFT or ped.x > ROAD_RIGHT)

    def test_fair_spawn_never_blocks_all_three_lanes(self) -> None:
        state = GameState(rng=random.Random(5))
        state.start_new_game()
        state.enemies = [
            EnemyCar(0, LANE_CENTERS[0], -80.0, 52, 92, "sedan", (0, 0, 0), 0.6),
            EnemyCar(1, LANE_CENTERS[1], -80.0, 52, 92, "taxi", (0, 0, 0), 0.6),
        ]
        spawned = state.spawn_enemy_car()
        self.assertFalse(spawned)

    def test_highscore_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            hs_path = Path(tmp) / "hs.json"
            self.assertEqual(load_high_score(hs_path), 0)
            save_high_score(1234, hs_path)
            self.assertEqual(load_high_score(hs_path), 1234)

    def test_headless_render_smoke(self) -> None:
        pygame.init()
        try:
            screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
            renderer = CarGameRenderer(screen)
            sounds = SoundManager()
            state = GameState(rng=random.Random(7))

            for mode in ("menu", "playing", "paused", "game_over"):
                state.status = mode  # type: ignore[assignment]
                if mode == "playing":
                    state.level_banner_timer = 1.0
                renderer.render(state, sounds)
        finally:
            pygame.quit()


if __name__ == "__main__":
    unittest.main()
