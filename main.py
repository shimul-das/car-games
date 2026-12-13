"""3-Lane Highway Car Game with roadside trees, plants, pedestrians, and progressive speed."""

from __future__ import annotations

import asyncio
import math
import random
import sys
import pygame

from game_logic import (
    LANE_CENTERS,
    LANE_COUNT,
    LANE_WIDTH,
    ROAD_LEFT,
    ROAD_RIGHT,
    ROAD_WIDTH,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    EnemyCar,
    GameState,
    Pedestrian,
    PlayerCar,
    SceneryObject,
)
from sounds import SoundManager

# Palette
GRASS_LIGHT = (76, 158, 66)
GRASS_DARK = (64, 140, 56)
SIDEWALK_BG = (176, 182, 186)
SIDEWALK_LINE = (148, 154, 158)
ASPHALT_MAIN = (46, 50, 58)
ASPHALT_ALT = (42, 46, 54)
LANE_LINE_COLOR = (235, 238, 242)
CURB_RED = (205, 58, 52)
CURB_WHITE = (238, 240, 242)
SHADOW_COLOR = (20, 24, 28, 95)


def darken(color: tuple[int, int, int], factor: float = 0.72) -> tuple[int, int, int]:
    return (
        max(0, int(color[0] * factor)),
        max(0, int(color[1] * factor)),
        max(0, int(color[2] * factor)),
    )


def lighten(color: tuple[int, int, int], amount: int = 38) -> tuple[int, int, int]:
    return (
        min(255, color[0] + amount),
        min(255, color[1] + amount),
        min(255, color[2] + amount),
    )


class CarGameRenderer:
    """Renders the 3-lane highway, roadside environment, cars, and HUD."""

    def __init__(self, screen: pygame.Surface) -> None:
        self.screen = screen
        self.font_title = pygame.font.SysFont("segoeui", 44, bold=True)
        self.font_large = pygame.font.SysFont("segoeui", 30, bold=True)
        self.font_med = pygame.font.SysFont("segoeui", 20, bold=True)
        self.font_small = pygame.font.SysFont("segoeui", 16)
        self.font_tiny = pygame.font.SysFont("segoeui", 13, bold=True)

    def render(self, state: GameState, sounds: SoundManager) -> None:
        shake_x = 0
        shake_y = 0
        if state.shake_timer > 0:
            mag = int(9 * (state.shake_timer / 0.45))
            shake_x = random.randint(-mag, mag)
            shake_y = random.randint(-mag, mag)

        world = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        self._draw_road_and_verges(world, state)
        self._draw_scenery(world, state.scenery)
        self._draw_pedestrians(world, state.pedestrians)
        self._draw_lampposts(world, state.road_scroll)

        for enemy in state.enemies:
            self._draw_enemy_car(world, enemy)

        self._draw_player_car(world, state.player, state.status == "playing")
        self._draw_particles(world, state)

        self.screen.blit(world, (shake_x, shake_y))
        self._draw_hud(state, sounds)

        if state.level_banner_timer > 0 and state.status == "playing":
            self._draw_level_banner(state.level, state.level_banner_timer)

        if state.status == "menu":
            self._draw_menu_overlay(state)
        elif state.status == "paused":
            self._draw_pause_overlay()
        elif state.status == "game_over":
            self._draw_game_over_overlay(state)

    def _draw_road_and_verges(self, surf: pygame.Surface, state: GameState) -> None:
        # Grass base on both sides
        surf.fill(GRASS_LIGHT)

        # Subtle scrolling grass stripes for sense of speed
        stripe_h = 80
        offset = int(state.road_scroll) % stripe_h
        for y in range(-stripe_h + offset, SCREEN_HEIGHT + stripe_h, stripe_h):
            pygame.draw.rect(surf, GRASS_DARK, (0, y, ROAD_LEFT, stripe_h // 2))
            pygame.draw.rect(
                surf, GRASS_DARK, (ROAD_RIGHT, y, SCREEN_WIDTH - ROAD_RIGHT, stripe_h // 2)
            )

        # Paved sidewalks on left (152..205) and right (595..648)
        pygame.draw.rect(surf, SIDEWALK_BG, (152, 0, ROAD_LEFT - 152, SCREEN_HEIGHT))
        pygame.draw.rect(surf, SIDEWALK_BG, (ROAD_RIGHT, 0, 648 - ROAD_RIGHT, SCREEN_HEIGHT))
        pygame.draw.line(surf, (125, 132, 138), (152, 0), (152, SCREEN_HEIGHT), 2)
        pygame.draw.line(surf, (125, 132, 138), (648, 0), (648, SCREEN_HEIGHT), 2)

        # Sidewalk paving joints
        tile_step = 40
        tile_off = int(state.road_scroll) % tile_step
        for y in range(-tile_step + tile_off, SCREEN_HEIGHT + tile_step, tile_step):
            pygame.draw.line(surf, SIDEWALK_LINE, (153, y), (ROAD_LEFT - 8, y), 1)
            pygame.draw.line(surf, SIDEWALK_LINE, (ROAD_RIGHT + 8, y), (647, y), 1)

        # Road asphalt
        pygame.draw.rect(surf, ASPHALT_MAIN, (ROAD_LEFT, 0, ROAD_WIDTH, SCREEN_HEIGHT))

        # Subtle tire-track wear along each of the 3 lanes
        for cx in LANE_CENTERS:
            pygame.draw.rect(surf, ASPHALT_ALT, (cx - 26, 0, 12, SCREEN_HEIGHT))
            pygame.draw.rect(surf, ASPHALT_ALT, (cx + 14, 0, 12, SCREEN_HEIGHT))

        # Alternating red-and-white road curbs
        curb_seg = 40
        curb_off = int(state.road_scroll * 1) % (curb_seg * 2)
        for idx, y in enumerate(
            range(-curb_seg * 2 + curb_off, SCREEN_HEIGHT + curb_seg * 2, curb_seg)
        ):
            color = CURB_RED if idx % 2 == 0 else CURB_WHITE
            pygame.draw.rect(surf, color, (ROAD_LEFT - 7, y, 7, curb_seg))
            pygame.draw.rect(surf, color, (ROAD_RIGHT, y, 7, curb_seg))

        # Solid outer white edge lines
        pygame.draw.line(surf, LANE_LINE_COLOR, (ROAD_LEFT + 3, 0), (ROAD_LEFT + 3, SCREEN_HEIGHT), 2)
        pygame.draw.line(surf, LANE_LINE_COLOR, (ROAD_RIGHT - 3, 0), (ROAD_RIGHT - 3, SCREEN_HEIGHT), 2)

        # Dashed 3-lane dividers
        dash_period = 80
        dash_len = 44
        dash_off = int(state.road_scroll) % dash_period
        for lane_idx in range(1, LANE_COUNT):
            div_x = ROAD_LEFT + lane_idx * LANE_WIDTH
            for y in range(-dash_period + dash_off, SCREEN_HEIGHT + dash_period, dash_period):
                pygame.draw.rect(surf, LANE_LINE_COLOR, (div_x - 3, y, 6, dash_len), border_radius=2)

    def _draw_lampposts(self, surf: pygame.Surface, road_scroll: float) -> None:
        spacing = 240
        off = int((road_scroll * 1.0)) % spacing
        # Use distance modulus via simple modulo visual repeat
        for y in range(-spacing + off, SCREEN_HEIGHT + spacing, spacing):
            # Left lamppost
            pygame.draw.circle(surf, (70, 74, 80), (195, y), 4)
            pygame.draw.line(surf, (105, 112, 120), (195, y), (206, y), 3)
            pygame.draw.circle(surf, (255, 240, 175), (207, y), 4)
            # Right lamppost
            pygame.draw.circle(surf, (70, 74, 80), (605, y), 4)
            pygame.draw.line(surf, (105, 112, 120), (605, y), (594, y), 3)
            pygame.draw.circle(surf, (255, 240, 175), (593, y), 4)

    def _draw_scenery(self, surf: pygame.Surface, scenery: list[SceneryObject]) -> None:
        for obj in scenery:
            x = int(obj.x)
            y = int(obj.y)
            s = obj.scale

            if obj.kind == "round_tree":
                r = int(23 * s)
                # Shadow
                shadow = pygame.Surface((r * 2 + 12, r * 2 + 12), pygame.SRCALPHA)
                pygame.draw.circle(shadow, (20, 40, 20, 75), (r + 8, r + 9), r)
                surf.blit(shadow, (x - r - 4, y - r - 2))
                # Trunk peek
                pygame.draw.rect(surf, (110, 72, 42), (x - 4, y + int(8 * s), 8, int(14 * s)), border_radius=2)
                # Canopy layers
                pygame.draw.circle(surf, darken(obj.primary_color, 0.85), (x, y), r)
                pygame.draw.circle(surf, obj.primary_color, (x - int(3 * s), y - int(3 * s)), int(r * 0.85))
                pygame.draw.circle(surf, obj.accent_color, (x - int(6 * s), y - int(7 * s)), int(r * 0.48))

            elif obj.kind == "pine_tree":
                w = int(38 * s)
                h = int(46 * s)
                shadow = pygame.Surface((w + 10, h + 10), pygame.SRCALPHA)
                pygame.draw.ellipse(shadow, (20, 40, 20, 70), (6, h // 2, w, h // 2))
                surf.blit(shadow, (x - w // 2, y - h // 4))
                pygame.draw.rect(surf, (95, 62, 36), (x - 3, y + int(10 * s), 6, int(12 * s)))
                for tier, scale_w in enumerate((1.0, 0.78, 0.55)):
                    ty = y - tier * int(10 * s)
                    half_w = int((w // 2) * scale_w)
                    col = obj.primary_color if tier < 2 else obj.accent_color
                    pts = [(x, ty - int(22 * s)), (x - half_w, ty + int(10 * s)), (x + half_w, ty + int(10 * s))]
                    pygame.draw.polygon(surf, col, pts)

            elif obj.kind == "palm_tree":
                # Trunk + radiating tropical leaves
                pygame.draw.circle(surf, (45, 95, 40), (x + 5, y + 6), int(16 * s))
                pygame.draw.line(surf, (130, 92, 54), (x - 3, y + int(14 * s)), (x, y), max(4, int(5 * s)))
                for angle_deg in range(0, 360, 60):
                    rad = math.radians(angle_deg)
                    lx = x + int(math.cos(rad) * 22 * s)
                    ly = y + int(math.sin(rad) * 20 * s)
                    pygame.draw.line(surf, obj.primary_color, (x, y), (lx, ly), max(4, int(5 * s)))
                    pygame.draw.circle(surf, obj.accent_color, (lx, ly), max(3, int(4 * s)))
                pygame.draw.circle(surf, (104, 70, 36), (x, y), max(3, int(4 * s)))

            elif obj.kind == "bush":
                r = int(14 * s)
                pygame.draw.circle(surf, darken(obj.primary_color, 0.8), (x + 2, y + 2), r)
                pygame.draw.circle(surf, obj.primary_color, (x - int(5 * s), y), int(r * 0.8))
                pygame.draw.circle(surf, obj.primary_color, (x + int(6 * s), y + 1), int(r * 0.75))
                pygame.draw.circle(surf, obj.accent_color, (x, y - int(4 * s)), int(r * 0.65))

            else:  # flowers
                r = int(13 * s)
                pygame.draw.circle(surf, obj.primary_color, (x, y), r)
                pygame.draw.circle(surf, obj.primary_color, (x + int(7 * s), y + 3), int(r * 0.7))
                for dx, dy in ((-5, -3), (4, -5), (-2, 5), (6, 4)):
                    pygame.draw.circle(surf, obj.accent_color, (x + dx, y + dy), 3)
                    pygame.draw.circle(surf, (255, 225, 90), (x + dx, y + dy), 1)

    def _draw_pedestrians(self, surf: pygame.Surface, pedestrians: list[Pedestrian]) -> None:
        for ped in pedestrians:
            x = int(ped.x)
            y = int(ped.y)
            swing = math.sin(ped.phase) * 4.5

            # Ground shadow
            shadow = pygame.Surface((22, 14), pygame.SRCALPHA)
            pygame.draw.ellipse(shadow, (20, 24, 28, 85), (0, 0, 22, 14))
            surf.blit(shadow, (x - 9, y - 3))

            # Animated legs
            pygame.draw.line(surf, (44, 52, 64), (x - 3, y + 2), (x - 3, y + 8 + int(swing)), 3)
            pygame.draw.line(surf, (44, 52, 64), (x + 3, y + 2), (x + 3, y + 8 - int(swing)), 3)

            # Animated arms
            pygame.draw.line(surf, ped.skin_color, (x - 7, y - 1), (x - 8, y + 4 - int(swing * 0.8)), 3)
            pygame.draw.line(surf, ped.skin_color, (x + 7, y - 1), (x + 8, y + 4 + int(swing * 0.8)), 3)

            # Torso (shirt)
            pygame.draw.ellipse(surf, ped.shirt_color, (x - 7, y - 5, 14, 11))

            # Head & hair/hat
            pygame.draw.circle(surf, ped.skin_color, (x, y - 7), 5)
            if ped.has_hat:
                pygame.draw.circle(surf, darken(ped.shirt_color, 0.75), (x, y - 8), 5)
                pygame.draw.line(surf, darken(ped.shirt_color, 0.55), (x - 6, y - 6), (x + 6, y - 6), 2)
            else:
                hair_offset = -2 if ped.walk_dir < 0 else 1
                pygame.draw.arc(surf, (45, 32, 24), (x - 5, y - 12, 10, 8), 0, math.pi, 3)
                if hair_offset < 0:
                    pygame.draw.circle(surf, (45, 32, 24), (x, y - 8), 4)

    def _draw_car_surface(
        self,
        width: int,
        height: int,
        body_color: tuple[int, int, int],
        kind: str,
        facing_up: bool = True,
        headlights_on: bool = False,
    ) -> pygame.Surface:
        """Draw a clean top-down car sprite onto a transparent surface."""
        pad = 8
        surf = pygame.Surface((width + pad * 2, height + pad * 2), pygame.SRCALPHA)
        cx = pad + width // 2
        body_rect = pygame.Rect(pad, pad, width, height)

        # Ground shadow
        shadow_rect = body_rect.move(4, 5)
        pygame.draw.rect(surf, SHADOW_COLOR, shadow_rect, border_radius=11)

        # 4 Wheels
        wheel_w, wheel_h = 6, 16
        for wx in (pad - 3, pad + width - 3):
            pygame.draw.rect(surf, (24, 26, 30), (wx, pad + 14, wheel_w, wheel_h), border_radius=2)
            pygame.draw.rect(
                surf, (24, 26, 30), (wx, pad + height - 14 - wheel_h, wheel_w, wheel_h), border_radius=2
            )

        if kind == "truck":
            # Rear cargo box + front cab
            if facing_up:
                cargo_rect = pygame.Rect(pad + 1, pad + 34, width - 2, height - 36)
                cab_rect = pygame.Rect(pad + 3, pad + 2, width - 6, 36)
            else:
                cab_rect = pygame.Rect(pad + 3, pad + height - 38, width - 6, 36)
                cargo_rect = pygame.Rect(pad + 1, pad + 2, width - 2, height - 36)

            pygame.draw.rect(surf, body_color, cab_rect, border_radius=8)
            pygame.draw.rect(surf, (236, 240, 241), cargo_rect, border_radius=6)
            pygame.draw.rect(surf, (189, 195, 199), cargo_rect, width=2, border_radius=6)
            # Cargo ribs
            for ry in range(cargo_rect.top + 14, cargo_rect.bottom - 8, 16):
                pygame.draw.line(
                    surf, (208, 214, 218), (cargo_rect.left + 5, ry), (cargo_rect.right - 5, ry), 2
                )
            windshield_y = cab_rect.bottom - 14 if not facing_up else cab_rect.top + 7
            pygame.draw.rect(
                surf, (38, 52, 68), (cab_rect.left + 5, windshield_y, cab_rect.width - 10, 10), border_radius=3
            )
        else:
            # Main car chassis
            pygame.draw.rect(surf, body_color, body_rect, border_radius=12)
            pygame.draw.rect(surf, darken(body_color, 0.72), body_rect, width=2, border_radius=12)

            # Racing stripes for player & sports cars
            if kind in ("player", "sports"):
                stripe_col = (248, 249, 250) if kind == "player" else lighten(body_color, 55)
                pygame.draw.rect(surf, stripe_col, (cx - 6, pad + 4, 4, height - 8))
                pygame.draw.rect(surf, stripe_col, (cx + 2, pad + 4, 4, height - 8))

            # Cabin / roof
            roof_rect = pygame.Rect(pad + 7, pad + 24, width - 14, height - 48)
            pygame.draw.rect(surf, lighten(body_color, 18), roof_rect, border_radius=7)

            # Front & rear windshields
            front_glass_y = pad + 15 if facing_up else pad + height - 30
            rear_glass_y = pad + height - 27 if facing_up else pad + 15
            pygame.draw.rect(
                surf, (32, 46, 62), (pad + 7, front_glass_y, width - 14, 15), border_radius=4
            )
            pygame.draw.rect(
                surf, (32, 46, 62), (pad + 9, rear_glass_y, width - 18, 12), border_radius=3
            )

            # Taxi roof sign
            if kind == "taxi":
                pygame.draw.rect(surf, (255, 255, 255), (cx - 10, pad + height // 2 - 5, 20, 10), border_radius=2)
                pygame.draw.rect(surf, (30, 30, 30), (cx - 8, pad + height // 2 - 2, 16, 4))

            # SUV roof rack rails
            if kind == "suv":
                pygame.draw.line(surf, (44, 48, 54), (pad + 11, pad + 32), (pad + 11, pad + height - 32), 2)
                pygame.draw.line(
                    surf, (44, 48, 54), (pad + width - 11, pad + 32), (pad + width - 11, pad + height - 32), 2
                )

            # Side mirrors
            mirror_y = pad + 24 if facing_up else pad + height - 29
            pygame.draw.rect(surf, darken(body_color, 0.8), (pad - 3, mirror_y, 4, 7), border_radius=1)
            pygame.draw.rect(surf, darken(body_color, 0.8), (pad + width - 1, mirror_y, 4, 7), border_radius=1)

        # Headlights & Taillights
        head_y = pad + 2 if facing_up else pad + height - 6
        tail_y = pad + height - 6 if facing_up else pad + 2
        head_col = (255, 248, 195) if headlights_on else (245, 235, 170)
        pygame.draw.rect(surf, head_col, (pad + 6, head_y, 10, 4), border_radius=2)
        pygame.draw.rect(surf, head_col, (pad + width - 16, head_y, 10, 4), border_radius=2)
        pygame.draw.rect(surf, (235, 45, 45), (pad + 6, tail_y, 10, 4), border_radius=2)
        pygame.draw.rect(surf, (235, 45, 45), (pad + width - 16, tail_y, 10, 4), border_radius=2)

        return surf

    def _draw_player_car(self, surf: pygame.Surface, player: PlayerCar, active: bool) -> None:
        if active:
            # Subtle warm headlight cones ahead of the player car
            beam = pygame.Surface((120, 120), pygame.SRCALPHA)
            pygame.draw.polygon(beam, (255, 245, 185, 38), [(40, 120), (14, 0), (54, 0), (50, 120)])
            pygame.draw.polygon(beam, (255, 245, 185, 38), [(70, 120), (66, 0), (106, 0), (80, 120)])
            surf.blit(beam, (int(player.x) - 60, int(player.y - player.height / 2) - 112))

        car_surf = self._draw_car_surface(
            player.width,
            player.height,
            (220, 45, 55),
            kind="player",
            facing_up=True,
            headlights_on=True,
        )
        rotated = pygame.transform.rotozoom(car_surf, player.tilt_deg, 1.0)
        rect = rotated.get_rect(center=(int(player.x), int(player.y)))
        surf.blit(rotated, rect)

    def _draw_enemy_car(self, surf: pygame.Surface, enemy: EnemyCar) -> None:
        car_surf = self._draw_car_surface(
            enemy.width,
            enemy.height,
            enemy.color,
            kind=enemy.kind,
            facing_up=False,
            headlights_on=True,
        )
        rect = car_surf.get_rect(center=(int(enemy.x), int(enemy.y)))
        surf.blit(car_surf, rect)

    def _draw_particles(self, surf: pygame.Surface, state: GameState) -> None:
        for p in state.particles:
            alpha = max(0, min(255, int(255 * (p.life / p.max_life))))
            r = max(1, int(p.radius))
            psurf = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
            pygame.draw.circle(psurf, (*p.color, alpha), (r + 1, r + 1), r)
            surf.blit(psurf, (int(p.x) - r - 1, int(p.y) - r - 1))

    def _draw_hud(self, state: GameState, sounds: SoundManager) -> None:
        # Left panel: Score & Best
        self._draw_hud_card(12, 12, 178, 84, "SCORE", f"{int(state.score):,}", f"BEST: {state.high_score:,}")
        # Right panel: Level & Speed
        self._draw_hud_card(
            SCREEN_WIDTH - 190,
            12,
            178,
            84,
            f"LEVEL {state.level}",
            f"{state.speed_kmh()} km/h",
            f"PASSED: {state.cars_passed}",
        )

        # Small developer credit badge at top center between the two HUD cards
        dev_l1 = self.font_tiny.render("Developed by Pranto Mallik", True, (240, 244, 248))
        dev_l2 = self.font_tiny.render("ID: 261001006 | Green University", True, (134, 239, 172))
        dev_w = max(dev_l1.get_width(), dev_l2.get_width()) + 24
        dev_card = pygame.Surface((dev_w, 42), pygame.SRCALPHA)
        pygame.draw.rect(dev_card, (18, 22, 30, 175), dev_card.get_rect(), border_radius=10)
        pygame.draw.rect(dev_card, (255, 255, 255, 35), dev_card.get_rect(), width=1, border_radius=10)
        dev_card.blit(dev_l1, (dev_w // 2 - dev_l1.get_width() // 2, 5))
        dev_card.blit(dev_l2, (dev_w // 2 - dev_l2.get_width() // 2, 22))
        self.screen.blit(dev_card, (SCREEN_WIDTH // 2 - dev_w // 2, 12))

        # Small controls hint bar at bottom
        sound_label = "SOUND: OFF (M)" if sounds.muted else "SOUND: ON (M)"
        hint = self.font_tiny.render(f"LANE: <- / -> or A / D   |   PAUSE: P   |   {sound_label}", True, (240, 244, 248))
        badge = pygame.Surface((hint.get_width() + 20, 24), pygame.SRCALPHA)
        pygame.draw.rect(badge, (18, 22, 28, 175), badge.get_rect(), border_radius=8)
        badge.blit(hint, (10, 4))
        self.screen.blit(badge, (SCREEN_WIDTH // 2 - badge.get_width() // 2, SCREEN_HEIGHT - 30))

    def _draw_hud_card(
        self, x: int, y: int, w: int, h: int, label: str, main_val: str, sub_val: str
    ) -> None:
        card = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(card, (18, 22, 30, 195), (0, 0, w, h), border_radius=12)
        pygame.draw.rect(card, (255, 255, 255, 45), (0, 0, w, h), width=1, border_radius=12)

        lbl_surf = self.font_tiny.render(label, True, (165, 180, 200))
        val_surf = self.font_large.render(main_val, True, (255, 255, 255))
        sub_surf = self.font_tiny.render(sub_val, True, (250, 204, 21))

        card.blit(lbl_surf, (14, 8))
        card.blit(val_surf, (14, 25))
        card.blit(sub_surf, (14, 62))
        self.screen.blit(card, (x, y))

    def _draw_level_banner(self, level: int, timer: float) -> None:
        alpha = min(255, int(timer * 255)) if timer < 0.6 else 255
        banner = pygame.Surface((320, 56), pygame.SRCALPHA)
        pygame.draw.rect(banner, (245, 158, 11, int(alpha * 0.92)), (0, 0, 320, 56), border_radius=14)
        pygame.draw.rect(banner, (255, 255, 255, alpha), (0, 0, 320, 56), width=2, border_radius=14)
        txt = self.font_med.render(f"LEVEL {level}! SPEED UP!", True, (20, 24, 30))
        txt.set_alpha(alpha)
        banner.blit(txt, (160 - txt.get_width() // 2, 15))
        self.screen.blit(banner, (SCREEN_WIDTH // 2 - 160, 108))

    def _draw_menu_overlay(self, state: GameState) -> None:
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((12, 16, 22, 165))
        self.screen.blit(overlay, (0, 0))

        box = pygame.Rect(SCREEN_WIDTH // 2 - 230, 150, 460, 410)
        pygame.draw.rect(self.screen, (24, 30, 40), box, border_radius=18)
        pygame.draw.rect(self.screen, (239, 68, 68), box, width=3, border_radius=18)

        title = self.font_title.render("3-LANE HIGHWAY", True, (255, 255, 255))
        subtitle = self.font_med.render("Dodge traffic. Speed rises every level!", True, (250, 204, 21))
        self.screen.blit(title, (SCREEN_WIDTH // 2 - title.get_width() // 2, 176))
        self.screen.blit(subtitle, (SCREEN_WIDTH // 2 - subtitle.get_width() // 2, 232))

        lines = [
            "Controls: LEFT / RIGHT Arrow or A / D to change lanes",
            "Keys 1 / 2 / 3 or Mouse Click also switch lanes",
            "Crash into another car = Game Over!",
            f"Best Score: {state.high_score:,}",
        ]
        for idx, text in enumerate(lines):
            col = (210, 220, 232) if idx < 3 else (74, 222, 128)
            surf = self.font_small.render(text, True, col)
            self.screen.blit(surf, (SCREEN_WIDTH // 2 - surf.get_width() // 2, 282 + idx * 30))

        prompt = self.font_med.render("Press SPACE or ENTER to Drive", True, (255, 255, 255))
        btn = pygame.Rect(SCREEN_WIDTH // 2 - 165, 418, 330, 48)
        pygame.draw.rect(self.screen, (220, 38, 38), btn, border_radius=12)
        self.screen.blit(prompt, (SCREEN_WIDTH // 2 - prompt.get_width() // 2, 428))

        self._draw_credit_footer(486)

    def _draw_credit_footer(self, y: int) -> None:
        dev = self.font_small.render("Developed by Pranto Mallik", True, (226, 232, 240))
        uni = self.font_tiny.render("ID: 261001006  |  Green University", True, (134, 239, 172))
        self.screen.blit(dev, (SCREEN_WIDTH // 2 - dev.get_width() // 2, y))
        self.screen.blit(uni, (SCREEN_WIDTH // 2 - uni.get_width() // 2, y + 24))

    def _draw_pause_overlay(self) -> None:
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((12, 16, 22, 150))
        self.screen.blit(overlay, (0, 0))

        txt = self.font_title.render("PAUSED", True, (255, 255, 255))
        sub = self.font_med.render("Press P or SPACE to Resume", True, (203, 213, 225))
        self.screen.blit(txt, (SCREEN_WIDTH // 2 - txt.get_width() // 2, 290))
        self.screen.blit(sub, (SCREEN_WIDTH // 2 - sub.get_width() // 2, 350))

    def _draw_game_over_overlay(self, state: GameState) -> None:
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((18, 10, 12, 165))
        self.screen.blit(overlay, (0, 0))

        box = pygame.Rect(SCREEN_WIDTH // 2 - 210, 155, 420, 400)
        pygame.draw.rect(self.screen, (26, 28, 36), box, border_radius=18)
        pygame.draw.rect(self.screen, (239, 68, 68), box, width=3, border_radius=18)

        title = self.font_title.render("GAME OVER!", True, (248, 113, 113))
        sub = self.font_small.render("You crashed into traffic!", True, (203, 213, 225))
        self.screen.blit(title, (SCREEN_WIDTH // 2 - title.get_width() // 2, 180))
        self.screen.blit(sub, (SCREEN_WIDTH // 2 - sub.get_width() // 2, 234))

        stats = [
            f"Final Score: {int(state.score):,}",
            f"Level Reached: {state.level}",
            f"Cars Passed: {state.cars_passed}",
            f"Best Score: {state.high_score:,}",
        ]
        for idx, text in enumerate(stats):
            col = (250, 204, 21) if idx == 3 else (240, 244, 248)
            surf = self.font_med.render(text, True, col)
            self.screen.blit(surf, (SCREEN_WIDTH // 2 - surf.get_width() // 2, 274 + idx * 33))

        btn = pygame.Rect(SCREEN_WIDTH // 2 - 165, 420, 330, 46)
        pygame.draw.rect(self.screen, (34, 197, 94), btn, border_radius=12)
        retry = self.font_med.render("Press SPACE or R to Play Again", True, (15, 23, 42))
        self.screen.blit(retry, (SCREEN_WIDTH // 2 - retry.get_width() // 2, 429))

        self._draw_credit_footer(486)


async def main() -> None:
    pygame.init()
    pygame.display.set_caption("3-Lane Highway Car Game")
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    clock = pygame.time.Clock()

    state = GameState()
    renderer = CarGameRenderer(screen)
    sounds = SoundManager()

    running = True
    while running:
        dt = clock.tick(60) / 1000.0

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                sounds.ensure_ready()
                if event.key == pygame.K_ESCAPE and sys.platform != "emscripten":
                    running = False
                elif event.key == pygame.K_m:
                    sounds.toggle_mute()
                elif state.status == "menu":
                    if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                        state.start_new_game()
                elif state.status == "game_over":
                    if event.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_r):
                        state.start_new_game()
                elif state.status in ("playing", "paused"):
                    if event.key == pygame.K_p:
                        state.toggle_pause()
                    elif state.status == "paused" and event.key == pygame.K_SPACE:
                        state.toggle_pause()
                    elif state.status == "playing":
                        changed = False
                        if event.key in (pygame.K_LEFT, pygame.K_a):
                            changed = state.player.move_left()
                        elif event.key in (pygame.K_RIGHT, pygame.K_d):
                            changed = state.player.move_right()
                        elif event.key == pygame.K_1:
                            changed = state.player.set_lane(0)
                        elif event.key == pygame.K_2:
                            changed = state.player.set_lane(1)
                        elif event.key == pygame.K_3:
                            changed = state.player.set_lane(2)
                        if changed:
                            sounds.play_lane_change()
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                sounds.ensure_ready()
                if state.status == "menu":
                    state.start_new_game()
                elif state.status == "game_over":
                    state.start_new_game()
                elif state.status == "playing":
                    mx, _ = event.pos
                    if mx < state.player.x - 25:
                        if state.player.move_left():
                            sounds.play_lane_change()
                    elif mx > state.player.x + 25:
                        if state.player.move_right():
                            sounds.play_lane_change()

        state.update(dt)

        for ev in state.events:
            if ev == "level_up":
                sounds.play_level_up()
            elif ev == "crash":
                sounds.play_crash()

        renderer.render(state, sounds)
        pygame.display.flip()
        await asyncio.sleep(0)

    pygame.quit()


if __name__ == "__main__":
    asyncio.run(main())
