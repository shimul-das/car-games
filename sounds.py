"""Procedural retro-style sound effects using pygame.mixer (no external assets needed)."""

from __future__ import annotations

import array
import math
import random
import pygame


class SoundManager:
    """Synthesizes lightweight sound effects for lane changes, level-ups, and crashes."""

    def __init__(self) -> None:
        self.enabled = False
        self.muted = False
        self._lane_sfx: pygame.mixer.Sound | None = None
        self._level_sfx: pygame.mixer.Sound | None = None
        self._crash_sfx: pygame.mixer.Sound | None = None
        self._init_audio()

    def _init_audio(self) -> None:
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            self._lane_sfx = self._make_tone_sweep(260.0, 440.0, 0.08, volume=0.18)
            self._level_sfx = self._make_chime([523.25, 659.25, 783.99], 0.09, volume=0.22)
            self._crash_sfx = self._make_crash_noise(0.45, volume=0.35)
            self.enabled = True
        except Exception:
            self.enabled = False

    def ensure_ready(self) -> None:
        """Retry mixer setup after a user gesture (useful for browser autoplay rules)."""
        if not self.enabled:
            self._init_audio()

    @staticmethod
    def _make_tone_sweep(
        f_start: float, f_end: float, duration: float, volume: float = 0.2
    ) -> pygame.mixer.Sound:
        sample_rate = 22050
        n_samples = int(sample_rate * duration)
        buf = array.array("h")
        phase = 0.0
        for i in range(n_samples):
            t = i / max(1, n_samples - 1)
            freq = f_start + (f_end - f_start) * t
            phase += 2.0 * math.pi * freq / sample_rate
            env = (1.0 - t) ** 1.3
            val = int(math.sin(phase) * env * volume * 32767)
            buf.append(max(-32768, min(32767, val)))
        return pygame.mixer.Sound(buffer=buf.tobytes())

    @staticmethod
    def _make_chime(
        freqs: list[float], note_dur: float, volume: float = 0.22
    ) -> pygame.mixer.Sound:
        sample_rate = 22050
        buf = array.array("h")
        for freq in freqs:
            n_samples = int(sample_rate * note_dur)
            for i in range(n_samples):
                t = i / max(1, n_samples - 1)
                env = min(1.0, t * 8.0) * (1.0 - t) ** 0.8
                val = int(math.sin(2.0 * math.pi * freq * i / sample_rate) * env * volume * 32767)
                buf.append(max(-32768, min(32767, val)))
        return pygame.mixer.Sound(buffer=buf.tobytes())

    @staticmethod
    def _make_crash_noise(duration: float, volume: float = 0.35) -> pygame.mixer.Sound:
        sample_rate = 22050
        n_samples = int(sample_rate * duration)
        buf = array.array("h")
        rng = random.Random(42)
        low = 0.0
        for i in range(n_samples):
            t = i / max(1, n_samples - 1)
            white = rng.uniform(-1.0, 1.0)
            low = 0.82 * low + 0.18 * white  # Low-pass rumble + crunch
            thump = math.sin(2.0 * math.pi * 85.0 * (1.0 - 0.6 * t) * (i / sample_rate))
            env = (1.0 - t) ** 1.6
            val = int((0.7 * low + 0.3 * thump) * env * volume * 32767)
            buf.append(max(-32768, min(32767, val)))
        return pygame.mixer.Sound(buffer=buf.tobytes())

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        return self.muted

    def play_lane_change(self) -> None:
        if self.enabled and not self.muted and self._lane_sfx is not None:
            self._lane_sfx.play()

    def play_level_up(self) -> None:
        if self.enabled and not self.muted and self._level_sfx is not None:
            self._level_sfx.play()

    def play_crash(self) -> None:
        if self.enabled and not self.muted and self._crash_sfx is not None:
            self._crash_sfx.play()
