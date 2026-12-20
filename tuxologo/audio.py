"""Procedural WAV sound effects and gentle toggleable ambient music."""
from __future__ import annotations

import numpy as np
import pygame

SAMPLE_RATE = 22050


def _make_sound(samples: np.ndarray) -> pygame.mixer.Sound | None:
    try:
        arr = np.clip(samples, -1.0, 1.0)
        pcm = (arr * 32767.0).astype(np.int16)
        stereo = np.column_stack((pcm, pcm))
        return pygame.sndarray.make_sound(stereo)
    except Exception:
        return None


def _tone(freqs: list[tuple[float, float, float]], wave: str = "sine", vol: float = 0.25) -> np.ndarray:
    parts = []
    for freq, dur, gap in freqs:
        n = int(SAMPLE_RATE * dur)
        t = np.linspace(0.0, dur, n, endpoint=False)
        if wave == "triangle":
            sig = 2.0 * np.abs(2.0 * (t * freq - np.floor(t * freq + 0.5))) - 1.0
        else:
            sig = np.sin(2.0 * np.pi * freq * t)
        env = np.minimum(1.0, t / 0.012) * np.exp(-t * (4.5 / max(dur, 0.05)))
        parts.append(sig * env * vol)
        if gap > 0:
            parts.append(np.zeros(int(SAMPLE_RATE * gap)))
    return np.concatenate(parts) if parts else np.zeros(1)


def _ambient_loop() -> np.ndarray:
    # Gentle pastel music-box arpeggio in C major / A minor pentatonic
    notes = [
        523.25, 659.25, 783.99, 659.25,
        587.33, 698.46, 880.00, 698.46,
        440.00, 523.25, 659.25, 523.25,
        493.88, 587.33, 783.99, 587.33,
    ]
    step_dur = 0.42
    total = int(SAMPLE_RATE * step_dur * len(notes))
    buf = np.zeros(total, dtype=np.float64)
    for idx, freq in enumerate(notes):
        start = int(idx * step_dur * SAMPLE_RATE)
        dur = 0.9
        n = min(int(dur * SAMPLE_RATE), total - start)
        t = np.linspace(0.0, n / SAMPLE_RATE, n, endpoint=False)
        env = np.minimum(1.0, t / 0.015) * np.exp(-t * 3.8)
        sig = (np.sin(2.0 * np.pi * freq * t) + 0.25 * np.sin(4.0 * np.pi * freq * t)) * env * 0.07
        buf[start : start + n] += sig
    return buf


class AudioManager:
    """Manages procedural SFX and gentle background music with M/S toggles."""

    def __init__(self, sfx_on: bool = True, music_on: bool = False):
        self.sfx_on = sfx_on
        self.music_on = music_on
        self.available = False
        self.sounds: dict[str, pygame.mixer.Sound | None] = {}
        self._music_sound: pygame.mixer.Sound | None = None
        self._music_channel: pygame.mixer.Channel | None = None
        self._init_mixer()

    def _init_mixer(self) -> None:
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=2, buffer=1024)
            self.available = True
        except Exception:
            self.available = False
            return

        self.sounds["click"] = _make_sound(_tone([(680.0, 0.055, 0.0)], vol=0.18))
        self.sounds["run"] = _make_sound(_tone([(440.0, 0.08, 0.01), (659.25, 0.11, 0.0)], vol=0.20))
        self.sounds["done"] = _make_sound(
            _tone([(523.25, 0.09, 0.01), (659.25, 0.09, 0.01), (783.99, 0.18, 0.0)], vol=0.22)
        )
        self.sounds["save"] = _make_sound(_tone([(587.33, 0.08, 0.01), (880.0, 0.14, 0.0)], vol=0.20))
        self.sounds["error"] = _make_sound(_tone([(240.0, 0.11, 0.02), (185.0, 0.16, 0.0)], wave="triangle", vol=0.22))
        self._music_sound = _make_sound(_ambient_loop())
        if self.music_on:
            self._start_music()

    def play(self, name: str) -> None:
        if not self.available or not self.sfx_on:
            return
        snd = self.sounds.get(name)
        if snd is not None:
            try:
                snd.play()
            except Exception:
                pass

    def _start_music(self) -> None:
        if not self.available or self._music_sound is None:
            return
        try:
            self._music_channel = self._music_sound.play(loops=-1)
            if self._music_channel:
                self._music_channel.set_volume(0.22)
        except Exception:
            pass

    def _stop_music(self) -> None:
        if self._music_channel is not None:
            try:
                self._music_channel.stop()
            except Exception:
                pass
            self._music_channel = None

    def toggle_sfx(self) -> bool:
        self.sfx_on = not self.sfx_on
        if self.sfx_on:
            self.play("click")
        return self.sfx_on

    def toggle_music(self) -> bool:
        self.music_on = not self.music_on
        if self.music_on:
            self._start_music()
        else:
            self._stop_music()
        return self.music_on
