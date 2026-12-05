"""Original synthesized score and effects, with silent-device fallback."""

from array import array
from dataclasses import dataclass
from math import exp, sin, tau
from random import Random
from typing import TYPE_CHECKING

import pygame

from .world import ECHO_PULSE_TICKS, TICK_HZ

if TYPE_CHECKING:
    from .campaign import CampaignGame


RATE = 22_050
SCORE_GAIN = 0.28
CROSSFADE_MS = 460


@dataclass(frozen=True, slots=True)
class Tone:
    duration: float
    start: float
    end: float
    overtone: float
    volume: float = 0.30
    pulses: tuple[float, ...] = (0.0,)
    grit: float = 0.0
    layers: tuple[tuple[float, float, "Tone"], ...] = ()


EFFECTS = {
    "jump": Tone(0.09, 174, 282, 0.16, 0.23),
    "wall_jump": Tone(0.12, 211, 376, 0.24, 0.29),
    "land": Tone(0.08, 92, 53, 0.15, 0.13),
    "dash": Tone(0.17, 196, 70, 0.53, 0.44),
    "jet": Tone(0.24, 86, 395, 0.31, 0.37),
    "recharge": Tone(0.17, 410, 677, 0.26, 0.35, (0.0, 0.085)),
    "death": Tone(0.21, 142, 43, 0.31, 0.32),
    "break": Tone(0.15, 174, 58, 0.84, 0.36, grit=1.1, layers=(
        (0.035, 0.46, Tone(0.085, 1080, 500, 0.62, grit=0.5)),
        (0.079, 0.22, Tone(0.075, 680, 280, 0.77, grit=0.8)),
    )),
    "fragment": Tone(0.20, 494, 494, 0.37, 0.40, layers=(
        (0.047, 0.68, Tone(0.24, 659, 659, 0.31)),
        (0.105, 0.60, Tone(0.29, 988, 988, 0.21)),
    )),
    "log": Tone(0.12, 353, 403, 0.26, 0.22),
    "secret": Tone(0.34, 93, 54, 0.61, 0.44, layers=(
        (0.045, 0.72, Tone(0.25, 590, 470, 0.75)),
        (0.214, 0.39, Tone(0.27, 510, 402, 0.60)),
    )),
    "bulkhead": Tone(0.24, 115, 47, 0.58, 0.42, grit=0.58, layers=(
        (0.052, 0.54, Tone(0.075, 592, 316, 0.89, grit=0.46)),
        (0.148, 0.44, Tone(0.15, 82, 47, 0.48)),
    )),
    "chapter_transfer": Tone(0.60, 61, 135, 0.24, 0.40, layers=(
        (0.12, 0.48, Tone(0.32, 196, 198, 0.21)),
        (0.37, 0.50, Tone(0.39, 294, 261, 0.29)),
    )),
    "passage_current": Tone(0.42, 68, 153, 0.22, 0.26, grit=0.38, layers=(
        (0.13, 0.46, Tone(0.29, 173, 109, 0.39, grit=0.42)),
    )),
    "win": Tone(0.75, 196, 196, 0.26, 0.43, layers=(
        (0.07, 0.62, Tone(0.64, 294, 294, 0.23)),
        (0.15, 0.56, Tone(0.62, 392, 392, 0.38)),
        (0.24, 0.29, Tone(0.54, 587, 587, 0.33)),
    )),
    "beacon_locked": Tone(0.13, 229, 156, 0.47, 0.26, (0.0, 0.09)),
    "hyper_dash": Tone(0.18, 187, 64, 0.72, 0.42, grit=0.4, layers=(
        (0.022, 0.48, Tone(0.13, 297, 175, 0.53)),
    )),
    "wave_dash": Tone(0.20, 345, 141, 0.54, 0.43, layers=(
        (0.045, 0.61, Tone(0.20, 609, 947, 0.21)),
    )),
    "wall_bounce": Tone(0.21, 236, 504, 0.56, 0.41, layers=(
        (0.0, 0.64, Tone(0.08, 144, 61, 0.89, grit=0.65)),
    )),
    "super_dash": Tone(0.23, 150, 420, 0.47, 0.41, layers=(
        (0.036, 0.42, Tone(0.16, 455, 290, 0.42)),
    )),
    "coyote_jump": Tone(0.12, 228, 381, 0.27, 0.29),
    "neutral_jump": Tone(0.11, 193, 326, 0.51, 0.28, grit=0.16),
    "charge_launch": Tone(0.28, 125, 76, 0.85, 0.42, grit=0.53, layers=(
        (0.036, 0.55, Tone(0.23, 257, 509, 0.42)),
    )),
    "memo": Tone(0.22, 411, 355, 0.49, 0.36, layers=(
        (0.09, 0.55, Tone(0.23, 574, 489, 0.35)),
    )),
    "relic": Tone(0.25, 311, 311, 0.68, 0.38, layers=(
        (0.04, 0.62, Tone(0.23, 622, 622, 0.33)),
        (0.13, 0.37, Tone(0.24, 783, 783, 0.23)),
    )),
    "core": Tone(0.47, 147, 196, 0.52, 0.45, layers=(
        (0.085, 0.62, Tone(0.44, 349, 392, 0.29)),
        (0.19, 0.47, Tone(0.42, 587, 587, 0.36)),
    )),
    "archive_complete": Tone(1.3, 131, 131, 0.33, 0.43, layers=(
        (0.09, 0.47, Tone(0.87, 196, 196, 0.22)),
        (0.25, 0.54, Tone(1.04, 261, 261, 0.33)),
        (0.43, 0.61, Tone(1.10, 330, 330, 0.35)),
        (0.63, 0.48, Tone(0.94, 524, 524, 0.21)),
    )),
    "echo": Tone(0.13, 616, 470, 0.39, 0.53, tuple(tick / TICK_HZ for tick in ECHO_PULSE_TICKS)),
    "focus": Tone(0.045, 394, 299, 0.18, 0.12),
    "page": Tone(0.058, 322, 235, 0.18, 0.12),
}

@dataclass(frozen=True, slots=True)
class Score:
    bass: float
    fifth: float
    notes: tuple[tuple[float, float], ...]
    sustain: float
    overtone: float


SCORES = (
    Score(55.0, 82.41, ((0.48, 131), (2.20, 165), (5.18, 131), (9.05, 196)), 1.2, 0.35),
    Score(48.99, 73.42, ((0.52, 117), (1.10, 147), (4.51, 117), (5.10, 147), (8.52, 117)), 0.64, 0.51),
    Score(65.41, 98.0, ((0.56, 156), (1.34, 233), (5.46, 196), (6.21, 262), (9.28, 156)), 1.8, 0.23),
)


def effect_samples(tone: Tone) -> array:
    """Mix a synthesized transient and any delayed pulses or pitched voices."""
    pulse = array("h")
    phase = 0.0
    noise = Random(372) if tone.grit else None
    for tick in range(round(tone.duration * RATE)):
        t = tick / RATE
        blend = t / tone.duration
        phase += tau * (tone.start + (tone.end - tone.start) * blend) / RATE
        envelope = min(1.0, t * 230, (tone.duration - t) * 75) * exp(-2.6 * blend)
        signal = sin(phase) + tone.overtone * sin(phase * 1.51) * exp(-4 * blend)
        if noise is not None:
            signal += noise.uniform(-1, 1) * tone.grit * exp(-9 * blend)
        pulse.append(round(signal * envelope * 9600))
    if tone.pulses == (0.0,) and not tone.layers:
        return pulse

    tracks = [(round(delay * RATE), 0.88 ** index, pulse) for index, delay in enumerate(tone.pulses)]
    tracks.extend((round(delay * RATE), gain, effect_samples(layer)) for delay, gain, layer in tone.layers)
    length = max(start + len(track) for start, _, track in tracks)
    samples = [0] * length
    for start, gain, track in tracks:
        for frame, value in enumerate(track, start):
            samples[frame] += round(gain * value)
    return array("h", (min(32767, max(-32768, sample)) for sample in samples))


def score_samples(chapter: int) -> array:
    score = SCORES[chapter - 1]
    duration = 12
    # Whole cycles keep the low voices continuous when the buffer loops.
    bass = round(score.bass * duration) / duration
    fifth = round(score.fifth * duration) / duration
    samples = array("h")
    for tick in range(duration * RATE):
        t = tick / RATE
        tide = 0.67 + 0.21 * sin(tau * t / duration)
        bed = (0.58 * sin(tau * bass * t) + 0.29 * sin(tau * fifth * t)) * tide
        samples.append(round(bed * 9600))
    for delay, frequency in score.notes:
        start = round(delay * RATE)
        for tick in range(round(score.sustain * RATE)):
            beat = tick / RATE
            phase = tau * frequency * beat
            envelope = min(1.0, beat * 18, (score.sustain - beat) * 8) * exp(-3.1 * beat / score.sustain)
            bell = (sin(phase) + score.overtone * sin(phase * 2.03)) * envelope
            samples[start + tick] += round(bell * 2470)
    return samples


class CueTracker:
    """Add quiet focus and page cues to the same events used by the recorder."""

    def __init__(self) -> None:
        self._previous = ("", -1, -1)

    def events(self, game: "CampaignGame") -> tuple[str, ...]:
        mode, index, page = self._previous
        cursor = game.settings_index if game.mode == "settings" else game.selection
        self._previous = (game.mode, cursor, game.story_index)
        cues = dict.fromkeys(game.audio_events)
        if "coyote_jump" in cues:
            cues.pop("jump", None)
        if mode == game.mode and mode in {"select", "settings"} and index != cursor:
            cues["focus"] = None
        if mode == game.mode == "log" and page != game.story_index:
            cues["page"] = None
        return tuple(cues)


def ambience_chapter(game: "CampaignGame") -> int:
    passage = getattr(game, "passage", None)
    if passage is not None and passage.progress >= 0.55:
        return passage.target_room.chapter
    return game.room.chapter


class Audio:
    def __init__(self) -> None:
        self._effects: dict[str, pygame.mixer.Sound] = {}
        self._ambience: dict[int, pygame.mixer.Sound] = {}
        self._channels: tuple[pygame.mixer.Channel, ...] = ()
        self._active = 0
        self._chapter = 0
        self._gain = SCORE_GAIN
        self._cues = CueTracker()
        try:
            pygame.mixer.init(frequency=RATE, size=-16, channels=1, buffer=512, allowedchanges=0)
            if pygame.mixer.get_init() == (RATE, -16, 1):
                pygame.mixer.set_reserved(2)
                self._channels = pygame.mixer.Channel(0), pygame.mixer.Channel(1)
                # Prepare on startup, away from the first playable frame of each chapter.
                for chapter in range(1, len(SCORES) + 1):
                    self._ambience[chapter] = pygame.mixer.Sound(buffer=score_samples(chapter).tobytes())
                for event, tone in EFFECTS.items():
                    sound = pygame.mixer.Sound(buffer=effect_samples(tone).tobytes())
                    sound.set_volume(tone.volume)
                    self._effects[event] = sound
        except pygame.error:
            self._channels = ()

    def tick(self, game: "CampaignGame") -> None:
        if not self._channels:
            return
        cues = self._cues.events(game)
        if game.progress.muted:
            if self._chapter:
                pygame.mixer.stop()
                self._chapter = 0
            return

        passage = getattr(game, "passage", None)
        chapter = ambience_chapter(game)
        quiet = game.mode in {"log", "pause", "settings", "death"}
        if game.mode == "passage" and passage is not None:
            quiet = bool(passage.dialogue)
        target = SCORE_GAIN * (0.48 if quiet else 1.0)
        self._gain += (target - self._gain) * 0.14
        if chapter != self._chapter:
            if self._chapter:
                self._channels[self._active].fadeout(CROSSFADE_MS)
                self._active = 1 - self._active
            self._channels[self._active].play(self._ambience[chapter], loops=-1, fade_ms=CROSSFADE_MS)
            self._chapter = chapter
        self._channels[self._active].set_volume(self._gain)

        for event in cues:
            sound = self._effects.get(event)
            if sound is not None:
                sound.play()
