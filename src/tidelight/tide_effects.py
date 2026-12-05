"""Localized, deterministic animation sampled from the campaign feedback queue."""

from __future__ import annotations

from collections.abc import Collection
from math import cos, hypot, sin, tau
from random import Random
from typing import TYPE_CHECKING

import pygame

if TYPE_CHECKING:
    from .campaign import VisualCue
    from .viewmodel import CampaignViewModel
    from .world import FeedbackCue


Color = tuple[int, int, int]
Point = tuple[int, int]
BRASS: Color = (241, 181, 116)
GOLD: Color = (177, 123, 78)
PEARL: Color = (235, 230, 208)
WATER: Color = (123, 206, 197)
INK: Color = (5, 13, 19)
VIOLET: Color = (212, 179, 236)

PICKUPS = {
    "fragment": ("Signal fragment", BRASS),
    "relic": ("Rig relic", BRASS),
    "memo": ("Crew memo", WATER),
    "core": ("Signal core", VIOLET),
}
PICKUP_TILES = {"*": "fragment", "r": "relic", "m": "memo", "a": "core"}

EFFECT_LIFETIME = {
    "break": 27,
    "fragment": 37,
    "relic": 42,
    "memo": 44,
    "core": 56,
    "recharge": 21,
    "secret": 42,
    "win": 57,
    "hyper_dash": 24,
    "wave_dash": 24,
    "wall_bounce": 24,
    "coyote_jump": 24,
    "neutral_jump": 24,
    "super_dash": 30,
    "charge_launch": 36,
}
_ADVANCED_ACCENTS = {
    "hyper_dash": BRASS, "wave_dash": WATER, "wall_bounce": PEARL,
    "coyote_jump": GOLD, "neutral_jump": WATER,
    "super_dash": BRASS, "charge_launch": VIOLET,
}


def _diamond(canvas: pygame.Surface, x: int, y: int, radius: int, color: Color, width: int = 1) -> None:
    pygame.draw.polygon(canvas, color, ((x, y - radius), (x + radius, y), (x, y + radius), (x - radius, y)), width)


def draw_pickup(canvas: pygame.Surface, kind: str, x: int, y: int) -> None:
    """Keep each tiny object identifiable by silhouette as well as color."""
    _, color = PICKUPS[kind]
    if kind == "relic":
        pygame.draw.arc(canvas, GOLD, (x - 4, y - 4, 9, 9), 0.26, 5.81, 2)
        pygame.draw.line(canvas, color, (x - 2, y - 3), (x + 2, y - 3))
        pygame.draw.line(canvas, color, (x - 2, y + 2), (x + 1, y + 2))
        pygame.draw.line(canvas, PEARL, (x + 2, y - 1), (x + 4, y - 1))
    elif kind == "memo":
        pygame.draw.polygon(canvas, color, ((x - 3, y - 4), (x + 1, y - 4), (x + 3, y - 2),
                                           (x + 3, y + 3), (x - 3, y + 3)))
        pygame.draw.line(canvas, INK, (x - 2, y), (x + 1, y))
        pygame.draw.line(canvas, INK, (x - 2, y + 2), (x, y + 2))
        pygame.draw.line(canvas, PEARL, (x - 2, y - 3), (x + 1, y - 3))
    elif kind == "core":
        pygame.draw.polygon(canvas, color, ((x, y - 5), (x + 2, y - 1), (x + 4, y), (x + 2, y + 1),
                                           (x, y + 4), (x - 2, y + 1), (x - 4, y), (x - 2, y - 1)))
        pygame.draw.line(canvas, PEARL, (x, y - 2), (x, y + 1))
    else:
        _diamond(canvas, x, y, 3, color)
        canvas.set_at((x, y), PEARL)


def _center(cue: FeedbackCue) -> Point:
    return round(cue.x), round(cue.y)


def _direction(cue: FeedbackCue) -> tuple[float, float]:
    length = hypot(cue.dx, cue.dy)
    return (cue.dx / length, cue.dy / length) if length else (1.0, 0.0)


class CueEffects:
    def __init__(self, size: Point) -> None:
        self._iris = pygame.Surface(size, pygame.SRCALPHA)
        self._departure = pygame.Surface(size)
        self._halo = pygame.Surface((101, 101), pygame.SRCALPHA)
        self._secret: VisualCue | None = None
        self._destination = ""
        self._has_departure = False

    @staticmethod
    def active(game: CampaignViewModel, kind: str, room_id: str | None = None) -> VisualCue | None:
        span = EFFECT_LIFETIME[kind]
        return next((event for event in reversed(game.visual_cues)
                     if event.cue.kind == kind and (room_id is None or event.room_id == room_id)
                     and 0 <= game.ticks - event.tick < span), None)

    def local(self, game: CampaignViewModel, kind: str) -> VisualCue | None:
        event = self.active(game, kind, game.room.id)
        return event if event is not None and event.tick > game.room_started else None

    @staticmethod
    def latest_local(game: CampaignViewModel, kinds: Collection[str]) -> VisualCue | None:
        return next((event for event in reversed(game.visual_cues)
                     if event.cue.kind in kinds and event.room_id == game.room.id
                     and event.tick > game.room_started
                     and 0 <= game.ticks - event.tick < EFFECT_LIFETIME[event.cue.kind]), None)

    def retain_departure(self, game: CampaignViewModel, old_room: str, old_frame: pygame.Surface) -> None:
        self._secret = self.active(game, "secret", old_room)
        self._destination = game.room.id
        self._has_departure = self._secret is not None
        if self._has_departure:
            self._departure.blit(old_frame, (0, 0))

    def arrival(self, game: CampaignViewModel) -> VisualCue | None:
        event = self._secret if self._destination == game.room.id else None
        if event is None and game.room.secret:
            candidate = self.active(game, "secret")
            if candidate is not None and candidate.room_id != game.room.id:
                event = candidate
        if event is not None and 0 <= game.ticks - event.tick < EFFECT_LIFETIME["secret"]:
            return event
        return None

    def _warmth(self, canvas: pygame.Surface, center: Point, radius: int, strength: int) -> None:
        radius = min(radius, 50)
        if radius < 2 or strength <= 0:
            return
        self._halo.fill((0, 0, 0, 0))
        for size in range(radius, 0, -2):
            alpha = round(strength * (1 - size / (radius + 1)) ** 1.3)
            pygame.draw.circle(self._halo, (*BRASS, alpha), (50, 50), size)
        canvas.blit(self._halo, (center[0] - 50, center[1] - 50))

    def room(self, canvas: pygame.Surface, game: CampaignViewModel, ceramic: Color) -> None:
        for event in game.visual_cues:
            if (event.room_id != game.room.id or event.tick <= game.room_started
                    or event.cue.kind not in EFFECT_LIFETIME):
                continue
            age = game.ticks - event.tick
            kind = event.cue.kind
            if not 0 <= age < EFFECT_LIFETIME[kind]:
                continue
            cue = event.cue
            if not game.presentation_motion:
                self._still(canvas, cue, ceramic)
            elif kind == "break":
                self._break(canvas, cue, age, ceramic)
            elif kind in {"fragment", "recharge"}:
                self._orbit(canvas, cue, age)
            elif kind in PICKUPS:
                self._collect(canvas, cue, age)
            elif kind == "win":
                self.beacon(canvas, event, game.ticks, True)
            elif kind == "secret":
                self._sonar(canvas, _center(cue), age, BRASS)
            else:
                self._launch(canvas, cue, age)

    @staticmethod
    def _still(canvas: pygame.Surface, cue: FeedbackCue, ceramic: Color) -> None:
        x, y = _center(cue)
        if cue.kind == "break":
            pygame.draw.lines(canvas, ceramic, False, ((x - 4, y + 3), (x - 4, y - 3), (x - 1, y - 3)))
            pygame.draw.lines(canvas, BRASS, False, ((x + 1, y + 3), (x + 4, y + 3), (x + 4, y - 3)))
        elif cue.kind == "recharge":
            pygame.draw.line(canvas, BRASS, (x, y - 4), (x, y + 4))
            pygame.draw.line(canvas, BRASS, (x - 4, y), (x + 4, y))
        elif cue.kind in PICKUPS:
            _, tint = PICKUPS[cue.kind]
            pygame.draw.lines(canvas, tint, False, ((x - 5, y - 1), (x - 5, y - 5), (x - 1, y - 5)))
            pygame.draw.lines(canvas, tint, False, ((x + 1, y + 5), (x + 5, y + 5), (x + 5, y + 1)))
        elif cue.kind in _ADVANCED_ACCENTS:
            dx, dy = _direction(cue)
            color = _ADVANCED_ACCENTS[cue.kind]
            _diamond(canvas, x, y, 4, color)
            pygame.draw.line(canvas, color, (x, y), (round(x + dx * 7), round(y + dy * 7)))
        else:
            _diamond(canvas, x, y, 6 if cue.kind == "win" else 4, BRASS)

    @staticmethod
    def _break(canvas: pygame.Surface, cue: FeedbackCue, age: int, ceramic: Color) -> None:
        x, y = _center(cue)
        dx, dy = _direction(cue)
        if age < 6:
            color = BRASS if age < 3 else ceramic
            pygame.draw.rect(canvas, color, (x - 3, y - 3, 7, 7), 1)
        random = Random((x << 17) + y * 97)
        for index in range(8):
            forward = random.uniform(0.42, 1.24)
            shear = random.uniform(-0.72, 0.72)
            initial = random.randrange(-3, 4), random.randrange(-3, 4)
            time = max(0, age - index % 2)
            drift = time * forward
            width = shear * time
            px = round(x + initial[0] + dx * drift - dy * width)
            py = round(y + initial[1] + dy * drift + dx * width + 0.033 * time * time)
            size = 2 if index % 3 and age < 16 else 1
            if age >= 21 and index % 2:
                continue
            color = (GOLD if age > 15 else BRASS) if index < 3 else ceramic
            slant = 1 if (age // 4 + index) % 2 else -1
            pygame.draw.polygon(canvas, color, ((px, py - size), (px + size, py), (px + slant, py + size)))

    @staticmethod
    def _orbit(canvas: pygame.Surface, cue: FeedbackCue, age: int) -> None:
        x, y = _center(cue)
        fragment = cue.kind == "fragment"
        count = 6 if fragment else 4
        rise = age / 9 if fragment else 0.0
        radius = 3 + min(age, 19) * (0.35 if fragment else 0.27)
        for index in range(count):
            angle = index * tau / count + age * 0.21
            px = round(x + cos(angle) * radius)
            py = round(y + sin(angle) * radius * 0.72 - rise)
            if age > 23 and index % 2:
                continue
            color = PEARL if index == 0 and age < 18 else BRASS if age < 22 else GOLD
            if age < 12 and index % 3 == 0:
                pygame.draw.line(canvas, color, (px, py - 1), (px, py + 1))
            else:
                pygame.draw.rect(canvas, color, (px, py, 1, 1))
        if age < 13:
            _diamond(canvas, x, y, 3 if fragment else 4, BRASS)

    def _collect(self, canvas: pygame.Surface, cue: FeedbackCue, age: int) -> None:
        x, y = _center(cue)
        kind = cue.kind
        color = PICKUPS[kind][1]
        if kind == "relic":
            for index in range(6):
                angle = index * tau / 6 + 0.2
                r = 4 + age * (0.17 + index % 3 * 0.10)
                px = round(x + r * cos(angle))
                py = round(y + r * sin(angle) + age * age * 0.008)
                ink = color if age < 19 else GOLD
                pygame.draw.line(canvas, ink, (px, py), (px + 1, py - 2 if age < 16 else py))
            if 4 <= age < 22:
                radius = 4 + age // 4
                pygame.draw.arc(canvas, GOLD, (x - radius, y - radius, radius * 2 + 1, radius * 2 + 1), 0.18, 5.62)
        elif kind == "memo":
            for index, basis in enumerate((-4, 0, 4)):
                offset = basis + round(sin(age * 0.27 + index) * 4)
                px, py = x + offset, y - 3 - age * (index + 3) // 8
                span = max(1, 4 - age // 10)
                pygame.draw.line(canvas, PEARL if index == 1 and age < 22 else color, (px, py), (px + span, py - 1))
        else:
            self._sonar(canvas, (x, y), age, color)
            if age < 33:
                length = 7 + min(age, 22) // 2
                pygame.draw.line(canvas, color, (x, y - length), (x, y + length // 2))
                pygame.draw.line(canvas, PEARL, (x - length // 2, y), (x + length // 2, y))
        if age < 17:
            draw_pickup(canvas, kind, x, y - age // 5)

    @staticmethod
    def _launch(canvas: pygame.Surface, cue: FeedbackCue, age: int) -> None:
        x, y = _center(cue)
        dx, dy = _direction(cue)
        kind = cue.kind
        color = _ADVANCED_ACCENTS[kind] if age < 16 else GOLD
        if kind in {"coyote_jump", "neutral_jump"}:
            rise = 2 + age // 2
            r = 4 + age // 3
            px, py = round(x + dx * rise), round(y + dy * rise)
            if kind == "coyote_jump":
                pygame.draw.lines(canvas, color, False, ((x - 5, y + 4), (x + 2, y + 4), (x + 4, y + 6)))
                pygame.draw.line(canvas, PEARL if age < 8 else color, (px, py), (px, py + 3))
            else:
                pygame.draw.arc(canvas, color, (px - r, py - r, r * 2 + 1, r * 2 + 1), 0.23, 2.81)
                pygame.draw.arc(canvas, color, (px - r, py - r, r * 2 + 1, r * 2 + 1), 3.56, 6.04)
            return
        burst = kind in {"super_dash", "charge_launch"}
        rays = 3 if kind == "wall_bounce" else 7 if burst else 5
        spread = 1 + age * 0.055
        for index in range(rays):
            offset = (index - (rays - 1) / 2) * spread
            drift = 2 + age * (0.31 + index / 28)
            tip_x, tip_y = x - dx * drift - dy * offset, y - dy * drift + dx * offset
            length = (10 if burst else 5) - min(4, age // 5) + index % 2
            start = round(tip_x - dx * length), round(tip_y - dy * length)
            tip = round(tip_x), round(tip_y)
            if kind == "wave_dash":
                mid = round(tip_x - dx * length / 2 - dy * 2), round(tip_y - dy * length / 2 + dx * 2)
                pygame.draw.lines(canvas, color, False, (start, mid, tip))
            else:
                pygame.draw.line(canvas, color, start, tip)
        if kind == "wall_bounce" and age < 11:
            pygame.draw.circle(canvas, PEARL, (x, y), 2 + age // 3, 1)
        elif kind == "charge_launch" and age < 21:
            _diamond(canvas, x, y, 4 + age // 2, color)

    @staticmethod
    def _sonar(canvas: pygame.Surface, center: Point, age: int, color: Color) -> None:
        x, y = center
        for delay in (0, 6, 13):
            wave = age - delay
            if not 0 <= wave < 20:
                continue
            radius = 4 + wave
            arc = pygame.Rect(x - radius, y - radius, radius * 2 + 1, radius * 2 + 1)
            pygame.draw.arc(canvas, color if wave < 11 else GOLD, arc, 0.16, 2.86)
            pygame.draw.arc(canvas, color if wave < 11 else GOLD, arc, 3.31, 6.01)

    def reveal(self, canvas: pygame.Surface, game: CampaignViewModel, spawn: Point) -> bool:
        event = self.arrival(game)
        if event is None:
            return False
        if not game.presentation_motion:
            _diamond(canvas, spawn[0], spawn[1], 7, BRASS)
            return True

        age = game.ticks - event.tick
        if age < 10 and event is self._secret and self._has_departure:
            x, y = _center(event.cue)
            # Frame high portals below the radio strip. The crop and rings share the
            # same offset, so the sonar stays attached to the original portal.
            offset = max(0, 139 - y)
            center = x, y + offset
            self._departure.set_alpha(round(200 * (1 - age / 10)))
            width, height = canvas.get_size()
            room = pygame.Rect(0, 32, width, height - 32)
            canvas.blit(self._departure, (0, room.y + offset), room)
            self._iris.fill((*INK, 118 - age * 5))
            pygame.draw.circle(self._iris, (0, 0, 0, 0), center, 13 + age * 2)
            canvas.blit(self._iris, (0, 0))
            self._sonar(canvas, center, age, PEARL)
            return True
        arrival_age = max(0, age - 10)
        if arrival_age < 19:
            openness = 1 - (1 - arrival_age / 19) ** 2
            self._iris.fill((*INK, round(145 * (1 - openness))))
            pygame.draw.circle(self._iris, (0, 0, 0, 0), spawn, round(14 + 282 * openness))
            canvas.blit(self._iris, (0, 0))
        self._sonar(canvas, spawn, arrival_age, WATER)
        return True

    def beacon(self, canvas: pygame.Surface, event: VisualCue, tick: int, motion: bool) -> None:
        x, y = _center(event.cue)
        age = tick - event.tick
        if not motion:
            _diamond(canvas, x, y, 6, BRASS)
            return
        strength = round(118 * max(0, 1 - age / EFFECT_LIFETIME["win"]))
        self._warmth(canvas, (x, y), 12 + age, strength)
        self._sonar(canvas, (x, y), age, BRASS)
        _diamond(canvas, x, y, 5, PEARL if age < 12 else BRASS)
