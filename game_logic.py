"""Core game state, physics, traffic spawning, scenery, and progression logic."""

from __future__ import annotations

import json
import math
import random
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

# Screen & Road Geometry
SCREEN_WIDTH = 800
SCREEN_HEIGHT = 700

ROAD_LEFT = 205
ROAD_WIDTH = 390
ROAD_RIGHT = ROAD_LEFT + ROAD_WIDTH  # 595
LANE_COUNT = 3
LANE_WIDTH = ROAD_WIDTH // LANE_COUNT  # 130
LANE_CENTERS = [
    ROAD_LEFT + LANE_WIDTH // 2 + i * LANE_WIDTH for i in range(LANE_COUNT)
]  # [270, 400, 530]

LEFT_GRASS_RANGE = (24, 140)
LEFT_SIDEWALK_RANGE = (162, 192)
RIGHT_SIDEWALK_RANGE = (608, 638)
RIGHT_GRASS_RANGE = (660, 776)

PLAYER_WIDTH = 54
PLAYER_HEIGHT = 96
PLAYER_Y = SCREEN_HEIGHT - 135

BASE_ROAD_SPEED = 290.0
MAX_ROAD_SPEED = 860.0
POINTS_PER_LEVEL = 220

HIGHSCORE_FILE = Path(__file__).with_name("highscore.json")

VehicleKind = Literal["sedan", "taxi", "sports", "suv", "truck"]
SceneryKind = Literal["round_tree", "pine_tree", "palm_tree", "bush", "flowers"]


VEHICLE_SPECS: dict[VehicleKind, dict[str, object]] = {
    "sedan": {
        "width": 52,
        "height": 92,
        "speed_factor": 0.62,
        "colors": [(52, 152, 219), (46, 204, 113), (155, 89, 182), (230, 126, 34)],
    },
    "taxi": {
        "width": 52,
        "height": 92,
        "speed_factor": 0.66,
        "colors": [(241, 196, 15)],
    },
    "sports": {
        "width": 50,
        "height": 88,
        "speed_factor": 0.54,  # Moves fast forward -> slower relative approach
        "colors": [(231, 76, 60), (26, 188, 156), (243, 156, 18)],
    },
    "suv": {
        "width": 58,
        "height": 102,
        "speed_factor": 0.72,
        "colors": [(52, 73, 94), (127, 140, 141), (39, 174, 96)],
    },
    "truck": {
        "width": 62,
        "height": 120,
        "speed_factor": 0.80,  # Heavy slow truck -> faster relative approach
        "colors": [(192, 57, 43), (41, 128, 185), (211, 84, 0), (149, 165, 166)],
    },
}

SHIRT_COLORS = [
    (231, 76, 60),
    (52, 152, 219),
    (241, 196, 15),
    (46, 204, 113),
    (155, 89, 182),
    (230, 126, 34),
    (236, 240, 241),
]
SKIN_TONES = [
    (241, 194, 155),
    (224, 172, 130),
    (198, 134, 90),
    (141, 85, 52),
]


@dataclass
class RectBox:
    """Axis-aligned bounding box for collision checks."""

    left: float
    top: float
    width: float
    height: float

    @property
    def right(self) -> float:
        return self.left + self.width

    @property
    def bottom(self) -> float:
        return self.top + self.height

    def overlaps(self, other: "RectBox") -> bool:
        return (
            self.left < other.right
            and self.right > other.left
            and self.top < other.bottom
            and self.bottom > other.top
        )


@dataclass
class PlayerCar:
    """Player vehicle controlled by changing between 3 lanes."""

    lane: int = 1
    x: float = float(LANE_CENTERS[1])
    y: float = float(PLAYER_Y)
    width: int = PLAYER_WIDTH
    height: int = PLAYER_HEIGHT
    tilt_deg: float = 0.0

    def move_left(self) -> bool:
        if self.lane > 0:
            self.lane -= 1
            return True
        return False

    def move_right(self) -> bool:
        if self.lane < LANE_COUNT - 1:
            self.lane += 1
            return True
        return False

    def set_lane(self, lane: int) -> bool:
        clamped = max(0, min(LANE_COUNT - 1, lane))
        if clamped != self.lane:
            self.lane = clamped
            return True
        return False

    def update(self, dt: float) -> None:
        target_x = float(LANE_CENTERS[self.lane])
        diff = target_x - self.x
        # Responsive smooth steering toward target lane center
        steer_speed = 1150.0
        max_step = steer_speed * dt
        if abs(diff) <= max_step:
            self.x = target_x
            self.tilt_deg *= max(0.0, 1.0 - 16.0 * dt)
        else:
            direction = 1.0 if diff > 0 else -1.0
            # Blend exponential ease with linear minimum for crisp feel
            step = direction * max(abs(diff) * min(1.0, 14.0 * dt), min(abs(diff), 420.0 * dt))
            self.x += step
            self.tilt_deg = max(-14.0, min(14.0, -diff * 0.14))

    def hitbox(self) -> RectBox:
        # Slightly inset hitbox for fair, non-frustrating collisions
        pad_x = 7
        pad_y = 8
        return RectBox(
            left=self.x - self.width / 2 + pad_x,
            top=self.y - self.height / 2 + pad_y,
            width=self.width - 2 * pad_x,
            height=self.height - 2 * pad_y,
        )


@dataclass
class EnemyCar:
    """Incoming traffic vehicle traveling along one of the 3 lanes."""

    lane: int
    x: float
    y: float
    width: int
    height: int
    kind: VehicleKind
    color: tuple[int, int, int]
    speed_factor: float
    passed: bool = False

    def hitbox(self) -> RectBox:
        pad_x = 6
        pad_y = 7
        return RectBox(
            left=self.x - self.width / 2 + pad_x,
            top=self.y - self.height / 2 + pad_y,
            width=self.width - 2 * pad_x,
            height=self.height - 2 * pad_y,
        )


@dataclass
class SceneryObject:
    """Trees, bushes, and flower patches lining both sides of the road."""

    x: float
    y: float
    side: Literal["left", "right"]
    kind: SceneryKind
    scale: float
    primary_color: tuple[int, int, int]
    accent_color: tuple[int, int, int]


@dataclass
class Pedestrian:
    """Animated person walking along the left or right sidewalk."""

    x: float
    y: float
    side: Literal["left", "right"]
    walk_dir: int  # -1 walking up, +1 walking down
    walk_speed: float
    shirt_color: tuple[int, int, int]
    skin_color: tuple[int, int, int]
    phase: float
    has_hat: bool = False


@dataclass
class Particle:
    """Sparks/smoke particle emitted on crash."""

    x: float
    y: float
    vx: float
    vy: float
    radius: float
    life: float
    max_life: float
    color: tuple[int, int, int]


def load_high_score(path: Path = HIGHSCORE_FILE) -> int:
    """Load saved high score safely (from browser localStorage or local JSON)."""
    if sys.platform == "emscripten" and path == HIGHSCORE_FILE:
        try:
            import platform  # type: ignore[import-not-found]

            val = platform.window.localStorage.getItem("three_lane_car_high_score")
            if val is not None:
                return max(0, int(val))
        except Exception:
            pass
    try:
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            return max(0, int(data.get("high_score", 0)))
    except (OSError, ValueError, TypeError):
        pass
    return 0


def save_high_score(score: int, path: Path = HIGHSCORE_FILE) -> None:
    """Persist high score safely (to browser localStorage or local JSON)."""
    if sys.platform == "emscripten" and path == HIGHSCORE_FILE:
        try:
            import platform  # type: ignore[import-not-found]

            platform.window.localStorage.setItem("three_lane_car_high_score", str(int(score)))
            return
        except Exception:
            pass
    try:
        path.write_text(json.dumps({"high_score": int(score)}, indent=2), encoding="utf-8")
    except OSError:
        pass


@dataclass
class GameState:
    """Complete simulation state for the 3-lane car game."""

    rng: random.Random = field(default_factory=random.Random)
    player: PlayerCar = field(default_factory=PlayerCar)
    enemies: list[EnemyCar] = field(default_factory=list)
    scenery: list[SceneryObject] = field(default_factory=list)
    pedestrians: list[Pedestrian] = field(default_factory=list)
    particles: list[Particle] = field(default_factory=list)

    status: Literal["menu", "playing", "paused", "game_over"] = "menu"
    score: float = 0.0
    high_score: int = 0
    cars_passed: int = 0
    level: int = 1
    road_speed: float = BASE_ROAD_SPEED
    distance_px: float = 0.0
    road_scroll: float = 0.0

    spawn_timer: float = 0.8
    level_banner_timer: float = 0.0
    shake_timer: float = 0.0
    crash_point: tuple[float, float] | None = None

    # Events generated on current frame for audio/UI feedback
    events: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.high_score = load_high_score()
        self._populate_initial_environment()

    def start_new_game(self) -> None:
        """Reset state and start playing immediately."""
        self.player = PlayerCar()
        self.enemies.clear()
        self.particles.clear()
        self.score = 0.0
        self.cars_passed = 0
        self.level = 1
        self.road_speed = BASE_ROAD_SPEED
        self.distance_px = 0.0
        self.spawn_timer = 0.75
        self.level_banner_timer = 0.0
        self.shake_timer = 0.0
        self.crash_point = None
        self.status = "playing"
        self.events.clear()
        self._populate_initial_environment()

    def toggle_pause(self) -> None:
        if self.status == "playing":
            self.status = "paused"
        elif self.status == "paused":
            self.status = "playing"

    def _populate_initial_environment(self) -> None:
        self.scenery.clear()
        self.pedestrians.clear()
        # Distribute trees, bushes, and flowers along both sides from top to bottom
        for y in range(-60, SCREEN_HEIGHT + 80, 75):
            for side in ("left", "right"):
                if self.rng.random() < 0.88:
                    self.scenery.append(self._make_scenery_object(side, y + self.rng.uniform(-22, 22)))
        for y in range(40, SCREEN_HEIGHT, 145):
            for side in ("left", "right"):
                if self.rng.random() < 0.65:
                    self.pedestrians.append(self._make_pedestrian(side, y + self.rng.uniform(-35, 35)))

    def _make_scenery_object(
        self, side: Literal["left", "right"], y: float
    ) -> SceneryObject:
        x_range = LEFT_GRASS_RANGE if side == "left" else RIGHT_GRASS_RANGE
        x = self.rng.uniform(*x_range)
        roll = self.rng.random()
        if roll < 0.34:
            kind: SceneryKind = "round_tree"
            primary = self.rng.choice([(39, 138, 62), (46, 160, 72), (34, 120, 56)])
            accent = (72, 187, 95)
            scale = self.rng.uniform(0.85, 1.25)
        elif roll < 0.56:
            kind = "pine_tree"
            primary = self.rng.choice([(25, 100, 52), (30, 118, 64)])
            accent = (45, 145, 82)
            scale = self.rng.uniform(0.85, 1.2)
        elif roll < 0.72:
            kind = "palm_tree"
            primary = (44, 155, 68)
            accent = (95, 195, 85)
            scale = self.rng.uniform(0.9, 1.15)
        elif roll < 0.88:
            kind = "bush"
            primary = self.rng.choice([(52, 158, 70), (62, 175, 82)])
            accent = (102, 204, 105)
            scale = self.rng.uniform(0.8, 1.2)
        else:
            kind = "flowers"
            primary = (58, 162, 72)
            accent = self.rng.choice(
                [(241, 90, 90), (247, 202, 24), (244, 143, 177), (255, 255, 255)]
            )
            scale = self.rng.uniform(0.9, 1.2)

        return SceneryObject(
            x=x,
            y=y,
            side=side,
            kind=kind,
            scale=scale,
            primary_color=primary,
            accent_color=accent,
        )

    def _make_pedestrian(self, side: Literal["left", "right"], y: float) -> Pedestrian:
        x_range = LEFT_SIDEWALK_RANGE if side == "left" else RIGHT_SIDEWALK_RANGE
        return Pedestrian(
            x=self.rng.uniform(*x_range),
            y=y,
            side=side,
            walk_dir=self.rng.choice([-1, 1]),
            walk_speed=self.rng.uniform(18.0, 34.0),
            shirt_color=self.rng.choice(SHIRT_COLORS),
            skin_color=self.rng.choice(SKIN_TONES),
            phase=self.rng.uniform(0.0, math.tau),
            has_hat=self.rng.random() < 0.3,
        )

    def compute_target_speed(self) -> float:
        """Gradually increase speed with score and level."""
        speed = BASE_ROAD_SPEED + self.score * 0.24
        return min(MAX_ROAD_SPEED, speed)

    def compute_level(self) -> int:
        return 1 + int(self.score // POINTS_PER_LEVEL)

    def speed_kmh(self) -> int:
        """Convert pixel road speed into an intuitive km/h speedometer value."""
        return int(round(self.road_speed * 0.21))

    def _is_lane_safe_to_spawn(self, lane: int, spawn_y: float, height: int) -> bool:
        """Ensure spawned car won't overlap in same lane or block all 3 lanes at once."""
        same_lane_clearance = 215.0 + height * 0.5
        for enemy in self.enemies:
            if enemy.lane == lane and abs(enemy.y - spawn_y) < same_lane_clearance:
                return False

        # Never create an impassable 3-lane wall in the vertical passability band
        band_half = 175.0
        blocked_lanes = {lane}
        for enemy in self.enemies:
            if abs(enemy.y - spawn_y) < band_half:
                blocked_lanes.add(enemy.lane)
        return len(blocked_lanes) < LANE_COUNT

    def spawn_enemy_car(self) -> bool:
        """Attempt to spawn a traffic car in an available, fair lane."""
        lanes = list(range(LANE_COUNT))
        self.rng.shuffle(lanes)

        # Unlock heavier/varied vehicles slightly as level grows
        choices: list[VehicleKind] = ["sedan", "taxi", "suv"]
        if self.level >= 2:
            choices.extend(["sports", "truck"])
        if self.level >= 4:
            choices.append("truck")
        kind: VehicleKind = self.rng.choice(choices)

        spec = VEHICLE_SPECS[kind]
        width = int(spec["width"])
        height = int(spec["height"])
        colors = spec["colors"]
        assert isinstance(colors, list)
        color = self.rng.choice(colors)
        speed_factor = float(spec["speed_factor"])

        spawn_y = -height * 0.7 - self.rng.uniform(10, 45)

        for lane in lanes:
            if self._is_lane_safe_to_spawn(lane, spawn_y, height):
                self.enemies.append(
                    EnemyCar(
                        lane=lane,
                        x=float(LANE_CENTERS[lane]),
                        y=spawn_y,
                        width=width,
                        height=height,
                        kind=kind,
                        color=color,
                        speed_factor=speed_factor,
                    )
                )
                return True
        return False

    def _trigger_crash(self, enemy: EnemyCar) -> None:
        self.status = "game_over"
        self.shake_timer = 0.45
        cx = (self.player.x + enemy.x) * 0.5
        cy = (self.player.y + enemy.y) * 0.5
        self.crash_point = (cx, cy)

        final_score = int(self.score)
        if final_score > self.high_score:
            self.high_score = final_score
            save_high_score(self.high_score)

        # Spawn fiery sparks and smoke debris
        for _ in range(36):
            angle = self.rng.uniform(0.0, math.tau)
            speed = self.rng.uniform(70.0, 320.0)
            life = self.rng.uniform(0.35, 0.95)
            color = self.rng.choice(
                [(255, 95, 45), (255, 195, 50), (235, 65, 50), (95, 95, 95)]
            )
            self.particles.append(
                Particle(
                    x=cx + self.rng.uniform(-14, 14),
                    y=cy + self.rng.uniform(-14, 14),
                    vx=math.cos(angle) * speed,
                    vy=math.sin(angle) * speed,
                    radius=self.rng.uniform(3.0, 8.5),
                    life=life,
                    max_life=life,
                    color=color,
                )
            )
        self.events.append("crash")

    def update(self, dt: float) -> None:
        """Advance simulation by dt seconds."""
        self.events.clear()
        dt = min(dt, 0.05)  # Clamp huge frame spikes

        if self.shake_timer > 0:
            self.shake_timer = max(0.0, self.shake_timer - dt)

        # Update crash particles even after game over
        for p in self.particles:
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.vx *= max(0.0, 1.0 - 2.5 * dt)
            p.vy *= max(0.0, 1.0 - 2.5 * dt)
            p.life -= dt
        self.particles = [p for p in self.particles if p.life > 0]

        if self.status == "menu":
            # Gentle idle scrolling on menu screen so roadside looks alive
            self._update_environment(dt, 140.0)
            self.road_scroll = (self.road_scroll + 140.0 * dt) % 240.0
            return

        if self.status != "playing":
            return

        # 1. Speed & Level Progression
        self.road_speed = self.compute_target_speed()
        scroll_delta = self.road_speed * dt
        self.distance_px += scroll_delta
        self.road_scroll = (self.road_scroll + scroll_delta) % 240.0
        self.score += scroll_delta * 0.055

        new_level = self.compute_level()
        if new_level > self.level:
            self.level = new_level
            self.level_banner_timer = 2.1
            self.events.append("level_up")

        if self.level_banner_timer > 0:
            self.level_banner_timer = max(0.0, self.level_banner_timer - dt)

        # 2. Player movement
        self.player.update(dt)

        # 3. Scenery (trees, bushes, flowers) & People
        self._update_environment(dt, self.road_speed)

        # 4. Enemy spawning (interval tightens gently with level)
        self.spawn_timer -= dt
        if self.spawn_timer <= 0:
            self.spawn_enemy_car()
            min_interval = max(0.36, 0.92 - (self.level - 1) * 0.075)
            max_interval = max(0.58, 1.45 - (self.level - 1) * 0.095)
            self.spawn_timer = self.rng.uniform(min_interval, max_interval)

        # 5. Move enemy cars & keep same-lane cars from stacking
        self.enemies.sort(key=lambda c: c.y, reverse=True)  # Front-most (highest y) first
        last_y_in_lane: dict[int, tuple[float, float]] = {}
        for enemy in self.enemies:
            rel_speed = self.road_speed * enemy.speed_factor
            new_y = enemy.y + rel_speed * dt
            if enemy.lane in last_y_in_lane:
                front_y, front_half_h = last_y_in_lane[enemy.lane]
                min_gap = front_half_h + enemy.height * 0.5 + 26.0
                if front_y - new_y < min_gap:
                    new_y = front_y - min_gap
            enemy.y = new_y
            last_y_in_lane[enemy.lane] = (enemy.y, enemy.height * 0.5)

            if not enemy.passed and enemy.y - enemy.height * 0.5 > self.player.y + self.player.height * 0.5:
                enemy.passed = True
                self.cars_passed += 1
                self.score += 12.0
                self.events.append("pass")

        self.enemies = [e for e in self.enemies if e.y - e.height * 0.5 < SCREEN_HEIGHT + 90]

        # 6. Check collisions
        player_box = self.player.hitbox()
        for enemy in self.enemies:
            if player_box.overlaps(enemy.hitbox()):
                self._trigger_crash(enemy)
                break

    def _update_environment(self, dt: float, speed: float) -> None:
        for obj in self.scenery:
            obj.y += speed * dt
            if obj.y > SCREEN_HEIGHT + 70:
                replacement = self._make_scenery_object(obj.side, -self.rng.uniform(45, 95))
                obj.x = replacement.x
                obj.y = replacement.y
                obj.kind = replacement.kind
                obj.scale = replacement.scale
                obj.primary_color = replacement.primary_color
                obj.accent_color = replacement.accent_color

        for ped in self.pedestrians:
            ped.y += (speed + ped.walk_dir * ped.walk_speed) * dt
            ped.phase = (ped.phase + dt * 7.5) % math.tau
            if ped.y > SCREEN_HEIGHT + 50:
                new_ped = self._make_pedestrian(ped.side, -self.rng.uniform(30, 80))
                ped.x = new_ped.x
                ped.y = new_ped.y
                ped.walk_dir = new_ped.walk_dir
                ped.walk_speed = new_ped.walk_speed
                ped.shirt_color = new_ped.shirt_color
                ped.skin_color = new_ped.skin_color
                ped.has_hat = new_ped.has_hat
