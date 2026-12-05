"""Chart room, deep-sea art, and radio console for the TideLight campaign."""

from __future__ import annotations

from dataclasses import dataclass
from importlib.resources import files
from io import BytesIO
from itertools import pairwise
from math import cos, pi, sin, tau
from random import Random
from typing import TYPE_CHECKING

import pygame

from .archive_art import ArchiveArt
from .chapter_art import chapter_backdrop, passage_backdrop
from .passage_view import PassageView
from .story import CHAPTER_SUBTITLES, CHART_LABELS, CHART_ROWS
from .tide_effects import PICKUPS, PICKUP_TILES, CueEffects, draw_pickup
from .view import HEIGHT, WIDTH, _time
from .world import CHARGE_RIG_TICKS, ECHO_PULSE_TICKS, ECHO_TICKS, MAX_ENERGY, TILE_SIZE

if TYPE_CHECKING:
    from .view import View
    from .viewmodel import CampaignViewModel, LevelViewModel, RoomViewModel


Color = tuple[int, int, int]
Point = tuple[int, int]
BLACK: Color = (5, 13, 19)
INK: Color = (10, 23, 29)
PAPER: Color = (233, 234, 224)
MUTED: Color = (167, 188, 186)
BRASS: Color = (241, 181, 116)
GOLD: Color = (171, 120, 77)
FOG: Color = (73, 100, 103)
CURRENT: Color = (94, 166, 159)
HAZARD: Color = (240, 145, 107)


@dataclass(frozen=True, slots=True)
class Water:
    surface: Color
    deep: Color
    haze: Color
    distant: Color
    shell: Color
    seam: Color
    edge: Color
    line: Color


WATERS = (
    Water((19, 44, 52), (8, 24, 34), (34, 67, 74), (14, 43, 52),
          (30, 63, 69), (19, 45, 54), (85, 125, 128), (49, 87, 93)),
    Water((38, 46, 49), (19, 26, 29), (57, 68, 65), (36, 48, 48),
          (58, 65, 60), (38, 49, 48), (117, 129, 112), (71, 91, 83)),
    Water((27, 35, 56), (10, 17, 31), (50, 60, 83), (21, 30, 54),
          (46, 53, 76), (31, 40, 62), (116, 129, 164), (62, 79, 108)),
)


@dataclass(frozen=True, slots=True)
class Landmark:
    kind: str
    x: int
    y: int
    size: int


LANDMARKS = {
    "dock": Landmark("hangar", 204, 126, 40),
    "intake": Landmark("bell", 117, 103, 33),
    "plenum": Landmark("aerial", 237, 115, 36),
    "service": Landmark("cable", 81, 102, 42),
    "vent": Landmark("chimneys", 222, 113, 32),
    "upwell": Landmark("vane", 163, 110, 31),
    "grid": Landmark("cable", 227, 113, 44),
    "turbine": Landmark("turbine", 181, 93, 29),
    "vault": Landmark("racks", 206, 99, 33),
    "breakwater": Landmark("bell", 255, 109, 30),
    "spire": Landmark("aerial", 172, 105, 43),
    "beacon": Landmark("lighthouse", 219, 129, 34),
    "annex": Landmark("hangar", 110, 99, 30),
    "observatory": Landmark("turbine", 147, 95, 34),
    "overpressure": Landmark("chimneys", 166, 116, 35),
    "hyper-lock": Landmark("cable", 156, 81, 54),
    "wave-tank": Landmark("vane", 190, 108, 39),
    "bounce-shaft": Landmark("aerial", 159, 97, 43),
    "surge-lock": Landmark("turbine", 184, 104, 41),
    "lip-work": Landmark("hangar", 144, 116, 39),
    "still-wall": Landmark("cable", 204, 94, 43),
    "keel-arc": Landmark("bell", 155, 120, 42),
    "shear-garden": Landmark("vane", 156, 110, 38),
    "flood-knot": Landmark("aerial", 200, 115, 46),
    "abyss-crown": Landmark("racks", 186, 94, 45),
    "hadal-engine": Landmark("turbine", 177, 110, 48),
    "dry-dock": Landmark("hangar", 161, 107, 46),
    "blind-pocket": Landmark("lighthouse", 216, 126, 40),
}
_CHART_LOCATIONS = {
    room.id: (row, column)
    for row, rooms in enumerate(CHART_ROWS)
    for column, room in enumerate(rooms)
}
_CHART_SLOTS = 5
_TECHNIQUE_MARKS = {
    "hyper_dash": "H", "wave_dash": "W", "wall_bounce": "B",
    "coyote_jump": "C", "neutral_jump": "N", "super_dash": "S", "charge_launch": "P",
}
_TECHNIQUE_NAMES = {
    "hyper_dash": "Hyperdash", "wave_dash": "Wavedash", "wall_bounce": "Wall bounce",
    "coyote_jump": "Coyote jump", "neutral_jump": "Neutral jump",
    "super_dash": "Super dash", "charge_launch": "Pressure launch",
}


@dataclass(frozen=True, slots=True)
class Particle:
    event: str
    x: float
    y: float
    vx: float
    vy: float
    tick: int
    life: int


def _pixel_font(filename: str, size: int) -> pygame.font.Font:
    resource = files("tidelight").joinpath("data", "fonts", filename)
    return pygame.font.Font(BytesIO(resource.read_bytes()), size)


def _mix(a: Color, b: Color, fraction: float) -> Color:
    return tuple(round(c + (d - c) * fraction) for c, d in zip(a, b, strict=True))


def _diamond(surface: pygame.Surface, x: int, y: int, radius: int, color: Color, width: int = 0) -> None:
    pygame.draw.polygon(surface, color, ((x, y - radius), (x + radius, y), (x, y + radius), (x - radius, y)), width)


def _arc_line(surface: pygame.Surface, color: Color, points: list[Point]) -> None:
    if len(points) > 1:
        pygame.draw.lines(surface, color, False, points)


def _water(chapter: int, seed: int) -> pygame.Surface:
    colors = WATERS[chapter - 1]
    art = pygame.Surface((WIDTH, HEIGHT))
    for y in range(HEIGHT):
        band = (y // 2) * 2 / HEIGHT
        pygame.draw.line(art, _mix(colors.surface, colors.deep, band), (0, y), (WIDTH - 1, y))

    random = Random(seed)
    for lane, color in enumerate((colors.haze, colors.distant, colors.deep)):
        ridge = []
        length = 27 + lane * 3
        for x in range(0, WIDTH + length, length):
            y = 113 + lane * 16 + random.randrange(-11, 10) + round(sin(x / 45 + lane) * 8)
            ridge.append((x, y))
        pygame.draw.polygon(art, color, [*ridge, (WIDTH, HEIGHT), (0, HEIGHT)])
    for offset in range(23, 126, 17):
        contour = [(x, offset + round(sin(x / 50 + offset) * 4 + cos(x / 82) * 5)) for x in range(0, WIDTH, 8)]
        _arc_line(art, _mix(colors.surface, colors.haze, 0.17), contour)

    for _ in range(960):
        x, y = random.randrange(WIDTH), random.randrange(HEIGHT)
        actual = art.get_at((x, y))[:3]
        art.set_at((x, y), _mix(actual, colors.haze, 0.21))
    return art


def _landmark(art: pygame.Surface, landmark: Landmark, colors: Water) -> None:
    x, y, size = landmark.x, landmark.y, landmark.size
    structure, trim = colors.distant, _mix(colors.distant, colors.haze, 0.46)
    kind = landmark.kind
    if kind == "hangar":
        pygame.draw.arc(art, trim, (x - size, y - size, size * 2, size * 2), 0, pi, 2)
        pygame.draw.arc(art, structure, (x - size + 8, y - size + 8, size * 2 - 16, size * 2 - 16), 0, pi, 3)
        for gap in (-size, -size + 12, size - 12, size):
            pygame.draw.line(art, structure, (x + gap, y), (x + gap, HEIGHT - 2), 3)
    elif kind == "bell":
        pygame.draw.lines(art, trim, False, ((x - 10, 17), (x - 10, y - 30), (x, y - 15)))
        pygame.draw.ellipse(art, structure, (x - size // 2, y - 17, size, 31))
        pygame.draw.ellipse(art, trim, (x - size // 2, y - 17, size, 31), 1)
        pygame.draw.circle(art, colors.deep, (x, y - 3), 7)
        pygame.draw.circle(art, trim, (x, y - 3), 7, 1)
        pygame.draw.line(art, trim, (x - 16, y + 12), (x + 16, y + 12))
    elif kind == "aerial":
        pygame.draw.polygon(art, structure, ((x - 12, HEIGHT), (x - 1, y - size), (x + 2, y - size), (x + 13, HEIGHT)), 1)
        for i in range(4):
            level = y - size + i * 16
            width = 8 + i * 5
            pygame.draw.line(art, trim, (x - width, level), (x + width, level))
            pygame.draw.line(art, structure, (x - width, level), (x + width, level + 16))
    elif kind == "cable":
        for lift in (0, 8, 13):
            points = [(xx, y + lift - round(((xx - x) / 12) ** 2)) for xx in range(x - size, x + size + 58, 4)]
            _arc_line(art, trim if not lift else structure, points)
        pygame.draw.line(art, structure, (x - size, y - 22), (x - size, HEIGHT), 5)
        pygame.draw.line(art, structure, (x + size, y - 15), (x + size, HEIGHT), 3)
    elif kind == "chimneys":
        for offset, height in ((-25, 34), (-9, 65), (7, 47), (20, 57)):
            tower = pygame.Rect(x + offset, y - height, 9, HEIGHT - y + height)
            pygame.draw.rect(art, structure, tower)
            pygame.draw.line(art, trim, tower.topleft, tower.topright, 2)
            pygame.draw.line(art, trim, tower.topleft, (tower.left, tower.bottom))
    elif kind == "vane":
        pygame.draw.line(art, structure, (x, 18), (x, HEIGHT), 2)
        pygame.draw.lines(art, trim, False, ((x - size, y), (x - 11, y - 13), (x + 20, y - 17)))
        pygame.draw.lines(art, structure, False, ((x - size, y + 19), (x - 4, y + 6), (x + 20, y + 5)), 2)
    elif kind == "turbine":
        pygame.draw.circle(art, structure, (x, y), size + 5, 4)
        pygame.draw.circle(art, trim, (x, y), size, 1)
        for i in range(4):
            angle = i * tau / 4 + 0.3
            a = x + round(cos(angle) * 5), y + round(sin(angle) * 5)
            b = x + round(cos(angle + 0.32) * (size - 3)), y + round(sin(angle + 0.32) * (size - 3))
            c = x + round(cos(angle + 0.65) * (size - 4)), y + round(sin(angle + 0.65) * (size - 4))
            pygame.draw.polygon(art, structure, (a, b, c))
        pygame.draw.circle(art, trim, (x, y), 6, 1)
    elif kind == "racks":
        for column in (-32, -15, 6, 24):
            pygame.draw.rect(art, structure, (x + column, y - size, 12, 78))
            for height in (-26, -8, 10, 27):
                pygame.draw.circle(art, trim, (x + column + 6, y + height), 4, 1)
    elif kind == "lighthouse":
        _lighthouse(art, x, y, size / 65, colors, distant=True)


def _lighthouse(
    art: pygame.Surface, x: int, y: int, scale: float, colors: Water, *, distant: bool = False
) -> Point:
    def point(dx: int, dy: int) -> Point:
        return x + round(dx * scale), y + round(dy * scale)

    shell = colors.distant if distant else (25, 44, 48)
    side = colors.haze if distant else (49, 69, 70)
    crossbars = colors.haze if distant else (69, 90, 87)
    pygame.draw.polygon(art, shell, [point(-25, 3), point(-14, -66), point(13, -66), point(21, 3)])
    pygame.draw.polygon(art, side, [point(-25, 3), point(-14, -66), point(-5, -66), point(-12, 3)])
    for offset in (-14, -4, 5):
        pygame.draw.line(art, shell, point(offset, -61), point(offset - 3, 5))
    for height in (-53, -39, -24, -10):
        pygame.draw.line(art, crossbars, point(-15, height), point(13, height))
        pygame.draw.line(art, colors.deep, point(-14, height + 1), point(13, height + 1))
    for offset in (-21, 15):
        pygame.draw.line(art, crossbars, point(offset, -63), point(offset - 3, -69))
    pygame.draw.line(art, crossbars, point(-23, -66), point(25, -66), max(1, round(2 * scale)))
    pygame.draw.polygon(art, side, [point(-17, -66), point(-17, -87), point(-3, -94), point(15, -84), point(15, -66)])
    pygame.draw.polygon(art, shell, [point(-21, -84), point(-4, -96), point(19, -84)])
    pygame.draw.line(art, crossbars, point(-4, -96), point(-3, -106))
    for offset in (-11, -4, 3):
        pygame.draw.line(art, colors.deep, point(offset, -84), point(offset, -68), max(1, round(2 * scale)))
    pygame.draw.line(art, crossbars, point(-36, 4), point(32, 4), max(1, round(2 * scale)))
    pygame.draw.line(art, colors.deep, point(-46, 8), point(39, 8), max(1, round(3 * scale)))
    return point(-5, -77)


def _drone(
    surface: pygame.Surface, x: int, y: int, facing: int, charge: bool, pose: int, *, scale: int = 1
) -> None:
    def at(dx: int, dy: int) -> Point:
        return x + dx * facing * scale, y + dy * scale

    body = [at(-5, -2), at(-5, -6), at(-2, -9 - pose), at(4, -9 - pose),
            at(6, -7 - pose), at(6, -3), at(3, -1), at(-3, -1)]
    pygame.draw.polygon(surface, BLACK, body)
    pygame.draw.lines(surface, (105, 141, 140), False, (at(-4, -6), at(-2, -8 - pose), at(4, -8 - pose)))
    pygame.draw.polygon(surface, (167, 158, 126), (at(-3, -6), at(-1, -7 - pose), at(4, -7 - pose), at(5, -5), at(3, -3), at(-2, -3)))
    pygame.draw.line(surface, (30, 54, 60), at(0, -6 - pose), at(5, -6 - pose), scale * 2)
    pygame.draw.line(surface, BRASS if charge else (184, 168, 127), at(3, -6 - pose), at(5, -6 - pose), scale)
    pygame.draw.line(surface, (114, 132, 119), at(-3, -2), at(2, -2), scale)
    pygame.draw.line(surface, FOG, at(-1, -9 - pose), at(-1, -11 - pose), scale)
    pygame.draw.line(surface, GOLD, at(-5, -5), at(-6, -5), scale)


class CampaignView:
    """Keep decorative transitions independent of the campaign's simulation."""

    def __init__(self, view: View) -> None:
        self.canvas = view.canvas
        self._scene = view.scene
        self._plates = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self._veil = pygame.Surface((WIDTH, HEIGHT))
        self._previous_frame = pygame.Surface((WIDTH, HEIGHT))
        self._transition_frame = pygame.Surface((WIDTH, HEIGHT))
        self._cues = CueEffects((WIDTH, HEIGHT))
        self._passage_view = PassageView((WIDTH, HEIGHT))
        self._stream = pygame.Surface((TILE_SIZE, TILE_SIZE), pygame.SRCALPHA)
        self._stream.fill((30, 112, 99, 62))
        self._font = _pixel_font("Tiny5-Regular.ttf", 12)
        self._body = _pixel_font("Tiny5-Regular.ttf", 16)
        self._caption = _pixel_font("Tiny5-Regular.ttf", 8)
        self._head = _pixel_font("Silkscreen-Bold.ttf", 16)
        self._wordmark = _pixel_font("Silkscreen-Bold.ttf", 32)
        self._title_art, self._lamp = self._build_title()
        self._chart_art = self._build_chart()
        self._archive_art = ArchiveArt((WIDTH, HEIGHT))
        self._room_key: tuple[str, tuple[str, ...]] | None = None
        self._art_cache: dict[str, pygame.Surface] = {}
        self._objects: list[tuple[str, int, int]] = []
        self._particles: list[Particle] = []
        self._last_effect: tuple[int, int] | None = None
        self._mode = ""
        self._mode_tick = 0
        self._previous_mode = ""
        self._presented_room = ""
        self._connected_arrival = False
        self._spawn: Point = (0, 0)
        self._arrival_radio = False
        self._focus_origin: Point = (0, 0)
        self._focus_target: Point = (0, 0)
        self._focus_tick = 0
        self._chart_start = -1

    def _text(
        self, text: str, x: int, y: int, *, color: Color = PAPER,
        font: pygame.font.Font | None = None, width: int | None = None,
    ) -> None:
        font = font or self._font
        if width is not None and font.size(text)[0] > width:
            while text and font.size(text.rstrip() + "...")[0] > width:
                text = text[:-1]
            text = text.rstrip() + "..."
        self.canvas.blit(font.render(text, False, color), (x, y))

    def _right(self, text: str, x: int, y: int, *, color: Color = MUTED) -> None:
        self._text(text, x - self._caption.size(text)[0], y, color=color, font=self._caption)

    @staticmethod
    def _wrap(text: str, font: pygame.font.Font, width: int) -> list[str]:
        lines = []
        for paragraph in text.splitlines():
            line = ""
            for word in paragraph.split():
                next_line = f"{line} {word}" if line else word
                if line and font.size(next_line)[0] > width:
                    lines.append(line)
                    line = word
                else:
                    line = next_line
            lines.append(line)
        return lines

    def _command(self, hotkey: str, action: str, x: int, y: int, *, primary: bool = False) -> None:
        color = BRASS if primary else MUTED
        self._text(hotkey, x, y + 1, color=color, font=self._caption)
        advance = self._caption.size(hotkey)[0] + 8
        if primary:
            pygame.draw.line(self.canvas, GOLD, (x, y + 13), (x + advance - 7, y + 13))
        self._text(action, x + advance, y)

    def _shade(self, alpha: int, area: pygame.Rect | None = None) -> None:
        self._veil.fill(BLACK)
        self._veil.set_alpha(alpha)
        if area is None:
            self.canvas.blit(self._veil, (0, 0))
        else:
            self.canvas.blit(self._veil, area.topleft, pygame.Rect(0, 0, area.w, area.h))

    @staticmethod
    def _motion(game: CampaignViewModel) -> bool:
        return getattr(game, "presentation_motion", not game.progress.reduced_motion)

    def draw(self, game: CampaignViewModel) -> pygame.Surface:
        if self._presented_room and self._presented_room != game.room.id:
            self._connected_arrival = self._mode == "passage" or game.transition_kind == "continuous"
            if not self._connected_arrival:
                self._cues.retain_departure(game, self._presented_room, self._previous_frame)
        self._presented_room = game.room.id
        if self._mode != game.mode:
            self._previous_mode = self._mode
            if self._previous_mode:
                self._transition_frame.blit(self._previous_frame, (0, 0))
                if self._previous_mode == "play" and game.mode == "archive_complete" and self._motion(game):
                    colors = WATERS[game.room.chapter - 1]
                    self._cues.room(self._transition_frame, game, _mix(colors.edge, PAPER, 0.24))
            self._mode = game.mode
            self._mode_tick = game.ticks
            self._arrival_radio = (game.mode == "log" and not self._connected_arrival
                                   and self._cues.arrival(game) is not None)
            if game.mode == "select":
                self._chart_start = -1
        if game.mode == "title":
            self._title(game)
        elif game.mode == "select":
            self._chart(game)
        elif game.mode == "settings":
            self._settings(game)
        elif game.mode == "archive_complete":
            self._archive_reward(game)
        elif game.mode == "win":
            self._ending(game)
        elif game.mode in {"passage", "pause", "log"} and game.passage is not None:
            self._passage(game)
            if game.mode == "pause":
                self._pause(game)
            elif game.mode == "log":
                self._radio(game)
        else:
            self._level(game)
            if game.mode == "pause":
                self._pause(game)
            elif game.mode == "log":
                self._radio(game)
            elif game.mode == "room_clear":
                self._clear(game)
        self._blend_transition(game)
        self._previous_frame.blit(self.canvas, (0, 0))
        return self.canvas

    def _blend_transition(self, game: CampaignViewModel) -> None:
        if (not self._previous_mode or not self._motion(game) or game.mode in {"death", "passage"}
                or self._previous_mode == "passage"):
            return
        if game.mode == "log" and self._cues.arrival(game) is not None:
            return
        age = game.ticks - self._mode_tick
        duration = 10
        if age >= duration:
            return
        remaining = (1 - age / duration) ** 2
        if game.mode == "play":
            if self._previous_mode == "death":
                self._shade(round(48 * remaining))
            return
        # The destination renders first and accepts input immediately. A dim trace of
        # the outgoing frame clears quickly, including when another scene interrupts it.
        self._transition_frame.set_alpha(round(130 * remaining))
        self.canvas.blit(self._transition_frame, (0, 0))

    @staticmethod
    def _build_title() -> tuple[pygame.Surface, Point]:
        colors = WATERS[0]
        art = _water(1, 104)
        shadow = (12, 34, 40)
        for index in range(7):
            x = 161 + 27 * index
            y = 129 + round(sin(index * 1.7) * 13)
            pygame.draw.rect(art, shadow, (x, y, 15 + index % 3 * 3, HEIGHT - y))
            pygame.draw.line(art, (27, 49, 50), (x, y), (x + 15, y))
        pygame.draw.polygon(art, (19, 45, 49), ((229, 55), (319, 13), (319, 100)))
        pygame.draw.polygon(art, (31, 54, 53), ((230, 57), (319, 35), (319, 77)))
        lamp = _lighthouse(art, 245, 158, 1.20, colors)
        for offset, span in ((11, 35), (19, 50), (27, 65), (43, 82)):
            pygame.draw.arc(art, (35, 64, 68), (lamp[0] - span, lamp[1] - span, span * 2, span * 2),
                            -0.2, offset / 44 + 0.3)
        pygame.draw.lines(art, (37, 60, 60), False, ((264, 154), (285, 150), (317, 156)))
        pygame.draw.lines(art, (43, 61, 57), False, ((268, 159), (286, 157), (302, 163)))
        return art, lamp

    @staticmethod
    def _build_chart() -> pygame.Surface:
        art = _water(3, 405)
        for step in range(5):
            offset = 32 + step * 16
            points = [(x, offset + round(sin(x / 37 + step * 0.26) * 5)) for x in range(0, WIDTH, 7)]
            _arc_line(art, (43, 61, 76), points)
        for x in range(17, WIDTH, 14):
            pygame.draw.line(art, (42, 59, 70), (x, 124), (x, 126))
        return art

    def _lamp_light(self, tick: int, live: bool) -> None:
        x, y = self._lamp
        pygame.draw.ellipse(self.canvas, (64, 76, 64), (x - 11, y - 7, 22, 15), 1)
        pygame.draw.circle(self.canvas, GOLD, (x, y), 6 if live else 4)
        pygame.draw.circle(self.canvas, BRASS, (x, y), 3)
        self.canvas.set_at((x, y - 1), PAPER)
        if live:
            offset = round(sin(tick * tau / 260) * 11)
            pygame.draw.line(self.canvas, (84, 92, 69), (x + 4, y - 1), (WIDTH - 2, y + offset))

    def _shortcuts(self, game: CampaignViewModel, y: int) -> None:
        progress = game.progress
        for x, name, state in ((16, "F2 Assist", "on" if progress.assist else "off"),
                               (112, "F3 Motion", "low" if progress.reduced_motion else "full"),
                               (217, "F4 Sound", "off" if progress.muted else "on")):
            self._text(f"{name} {state}", x, y, color=MUTED, font=self._caption)

    def _title(self, game: CampaignViewModel) -> None:
        self.canvas.blit(self._title_art, (0, 0))
        self._lamp_light(game.ticks, self._motion(game))
        pygame.draw.line(self.canvas, GOLD, (17, 30), (49, 30))
        self._text("TideLight", 14, 38, font=self._wordmark)
        self._text("The missing signal", 18, 83, color=MUTED, font=self._body)
        self._command("Enter", "Continue dive" if game.can_resume else "Begin dive", 18, 111, primary=True)
        self._command("Tab", "Sector chart", 18, 135)
        self._command("J", "Signal archive", 121, 135)
        self._command("O", "Settings", 236, 135)
        if game.notice:
            self._text(game.notice, 17, 14, color=BRASS, width=220)
        self._shade(172, pygame.Rect(0, 157, WIDTH, 23))
        self._shortcuts(game, 164)

    def _focus(self, target: Point, game: CampaignViewModel) -> Point:
        tick = game.ticks
        if not self._motion(game):
            self._focus_target = self._focus_origin = target
            return target
        fraction = max(0, min(1, (tick - self._focus_tick) / 8))
        elapsed = 1 - (1 - fraction) ** 3
        x = round(self._focus_origin[0] + (self._focus_target[0] - self._focus_origin[0]) * elapsed)
        y = round(self._focus_origin[1] + (self._focus_target[1] - self._focus_origin[1]) * elapsed)
        if target != self._focus_target:
            self._focus_origin, self._focus_target, self._focus_tick = (x, y), target, tick
        return x, y

    def _chart_position(self, room_id: str) -> Point:
        row, column = _CHART_LOCATIONS[room_id]
        spread = max(3, len(CHART_ROWS[row]) - 1)
        return 161 + round(126 * column / spread), 36 + 18 * (row - self._chart_start)

    def _chart(self, game: CampaignViewModel) -> None:
        self.canvas.blit(self._chart_art, (0, 0))
        self._shade(90)
        self._text("Sector chart", 15, 7, font=self._head)
        self._right("Arrows to navigate", 304, 15)
        selected = game.rooms[game.selection]
        selected_row, _ = _CHART_LOCATIONS[selected.id]
        first = self._chart_start
        if first < 0 or selected_row >= first + _CHART_SLOTS:
            first = max(0, selected_row - _CHART_SLOTS + 1)
        elif selected_row < first:
            first = selected_row
        if first != self._chart_start:
            self._chart_start = first
            self._focus_origin = self._focus_target = self._chart_position(selected.id)
        last = first + _CHART_SLOTS
        total = len(CHART_ROWS)
        self._text(f"{first + 1}-{min(last, total)}/{total}", 198, 15, color=MUTED, font=self._caption)
        pygame.draw.line(self.canvas, FOG, (308, 36), (308, 109))
        thumb_top = 36 + round(73 * first / total)
        thumb_bottom = 36 + round(73 * min(last, total) / total)
        pygame.draw.line(self.canvas, GOLD, (308, thumb_top), (308, thumb_bottom))

        for row, items in enumerate(CHART_ROWS[first:last], start=first):
            y = self._chart_position(items[0].id)[1]
            line_color = WATERS[row].line if row < len(game.chapters) else GOLD if items[0].advanced else FOG
            self._text(CHART_LABELS[row], 16, y - 7, color=MUTED, width=136)
            points = [self._chart_position(room.id) for room in items]
            for a, b in pairwise(points):
                pygame.draw.line(self.canvas, line_color, a, b)
            for room, (x, row_y) in zip(items, points, strict=True):
                unlocked = game.is_unlocked(room.id)
                cleared = room.id in game.progress.cleared
                color = BRASS if room.id == selected.id else MUTED if unlocked else FOG
                pygame.draw.circle(self.canvas, INK, (x, row_y), 5)
                if room.advanced:
                    chevron = ((x - 4, row_y + 3), (x, row_y - 3), (x + 4, row_y + 3))
                    pygame.draw.polygon(self.canvas, color, chevron, 0 if cleared else 1)
                elif room.secret:
                    _diamond(self.canvas, x, row_y, 4, color, 0 if cleared else 1)
                else:
                    pygame.draw.circle(self.canvas, color, (x, row_y), 3, 0 if cleared else 1)
                recovered = [BRASS] if room.id in game.progress.fragments else []
                recovered.extend(PICKUPS[item.kind][1] for item in room.items
                                 if f"{room.id}:{item.kind}" in game.progress.collectibles)
                for dot, tint in enumerate(recovered):
                    self.canvas.set_at((x - len(recovered) + 1 + dot * 2, row_y - 6), tint)
        target = self._chart_position(selected.id)
        x, y = self._focus(target, game)
        focus_color = GOLD if (x, y) == target else _mix(INK, GOLD, 0.55)
        pygame.draw.circle(self.canvas, focus_color, (x, y), 8, 1)
        pygame.draw.circle(self.canvas, BRASS, target, 5, 1)

        room = selected
        allowed = game.is_unlocked(room.id)
        hidden = room.secret and all(room.id not in found for found in (
            game.progress.secrets, game.progress.briefings, game.progress.cleared,
        ))
        if hidden:
            title = "Uncharted relay"
            detail = "Dive to chart this relay." if allowed else game.lock_hint(room.id)
        elif allowed:
            title = room.title
            best = game.progress.best.get(room.id)
            detail = f"Best {_time(best)}" if best else room.hint
        else:
            title = room.title if room.advanced else "Uncharted station"
            detail = game.lock_hint(room.id)
        self._shade(204, pygame.Rect(0, 121, WIDTH, 59))
        pygame.draw.line(self.canvas, FOG, (16, 122), (304, 122))
        self._text(title, 16, 125, font=self._body, width=188)
        self._text(game.notice or detail, 16, 142, color=MUTED, width=283)
        main = tuple(stage for stage in game.rooms if not stage.optional)
        cleared = sum(stage.id in game.progress.cleared for stage in main)
        self._right(f"{cleared}/{len(main)} charted   {game.collection_count}/{game.collection_total} archive", 304, 128)
        if allowed:
            self._command("Enter", "Dive", 16, 161, primary=True)
        self._command("Esc", "Return", 234, 161)

    def _settings(self, game: CampaignViewModel) -> None:
        self.canvas.blit(self._chart_art, (0, 0))
        self._shade(185)
        self._text("Settings", 16, 8, font=self._head)
        pygame.draw.line(self.canvas, FOG, (16, 33), (304, 33))

        rows = game.settings_rows
        index = game.settings_index
        capture = game.settings_capture
        self._right(f"{index + 1}/{len(rows)}", 304, 14)
        visible = 8
        first = min(max(0, index - 3), max(0, len(rows) - visible))
        for offset, (label, value) in enumerate(rows[first:first + visible]):
            y = 39 + offset * 12
            selected = first + offset == index
            if selected:
                pygame.draw.rect(self.canvas, (29, 51, 54), (16, y, 288, 13))
                pygame.draw.line(self.canvas, BRASS, (16, y), (16, y + 12))
            self._text(label, 25, y - 1, color=PAPER if selected else MUTED, width=139)
            if selected and capture:
                value = "Waiting for key..."
            self._text(value, 173, y - 1, color=BRASS if selected else MUTED, width=121)

        if len(rows) > visible:
            height = 94
            pygame.draw.line(self.canvas, FOG, (311, 39), (311, 39 + height))
            thumb_top = 39 + round(height * first / len(rows))
            thumb_bottom = 39 + round(height * (first + visible) / len(rows))
            pygame.draw.line(self.canvas, BRASS, (311, thumb_top), (311, thumb_bottom))

        pygame.draw.line(self.canvas, FOG, (16, 139), (304, 139))
        if game.notice or capture:
            feedback = game.notice or "Press an unused key."
            for line, message in enumerate(self._wrap(feedback, self._caption, 288)):
                self._text(message, 16, 144 + line * 8, color=BRASS, font=self._caption)
        if capture:
            self._command("Esc", "Cancel", 245, 162)
        else:
            self._command("Up / Down", "Select", 16, 162)
            self._command("Enter", "Change", 130, 162, primary=True)
            self._command("Esc", "Return", 232, 162)

    def _prepare_room(self, room: RoomViewModel, world: LevelViewModel, colors: Water) -> None:
        room_id = room.id
        self._room_key = room_id, world.tiles
        if room_id not in self._art_cache:
            seed = sum(ord(letter) * i for i, letter in enumerate(room_id, start=1))
            art = chapter_backdrop(room_id)
            if art is None:
                art = _water(room.chapter, seed)
                _landmark(art, LANDMARKS[room_id], colors)
            self._art_cache[room_id] = art
        self._plates.fill((0, 0, 0, 0))
        self._objects.clear()
        self._particles.clear()
        self._last_effect = None
        for row, cells in enumerate(world.tiles):
            for col, tile in enumerate(cells):
                if tile == "#":
                    self._plate(world, col, row, colors)
                elif tile != ".":
                    self._objects.append((tile, col * TILE_SIZE, row * TILE_SIZE))
                    if tile == "P":
                        self._spawn = (col * TILE_SIZE + 4, row * TILE_SIZE + 4)

    def _plate(self, world: LevelViewModel, col: int, row: int, colors: Water) -> None:
        x, y = col * TILE_SIZE, row * TILE_SIZE
        pygame.draw.rect(self._plates, colors.shell, (x, y, TILE_SIZE, TILE_SIZE))
        top = row == 0 or world.tiles[row - 1][col] != "#"
        left = col == 0 or world.tiles[row][col - 1] != "#"
        right = col == world.width - 1 or world.tiles[row][col + 1] != "#"
        if top:
            pygame.draw.line(self._plates, colors.edge, (x, y), (x + 7, y))
            pygame.draw.line(self._plates, colors.line, (x, y + 1), (x + 7, y + 1))
        if left:
            pygame.draw.line(self._plates, colors.edge, (x, y), (x, y + 7))
        if right:
            pygame.draw.line(self._plates, colors.line, (x + 7, y), (x + 7, y + 7))
        if row % 3 == 1 and col % 2 == 0:
            pygame.draw.line(self._plates, colors.seam, (x + 1, y + 5), (x + 7, y + 5))
        if (col * 3 + row * 5) % 11 == 0:
            self._plates.set_at((x + 4, y + 3), colors.line)
            self._plates.set_at((x + 5, y + 4), colors.seam)

    def _room_scene(self, room: RoomViewModel, world: LevelViewModel, moving: bool) -> Water:
        """Paint a world plate without the moving pilot, HUD, or view overlays."""
        colors = WATERS[room.chapter - 1]
        if (room.id, world.tiles) != self._room_key:
            self._prepare_room(room, world, colors)
        ticks = world.elapsed_ticks if moving else 0
        self._scene.blit(self._art_cache[room.id], (0, 0))
        if moving:
            self._silt(ticks, colors)
        for tile, x, y in self._objects:
            if tile == "U":
                self._current(x, y, ticks)
        self._scene.blit(self._plates, (0, 0))
        for tile, x, y in self._objects:
            if tile != "U":
                self._entity(tile, x, y, world, colors, ticks)
        return colors

    def _level(self, game: CampaignViewModel) -> None:
        world = game.world
        moving = self._motion(game)
        colors = self._room_scene(game.room, world, moving)
        if moving:
            self._effects(world, colors)
        else:
            self._particles.clear()
            self._last_effect = (world.identity, world.elapsed_ticks)
        self._cues.room(self._scene, game, _mix(colors.edge, PAPER, 0.24))
        if game.death_pose is None:
            self._pilot(game, moving, colors)
        else:
            self._death_pilot(game, moving, colors)
        amount = min(2, (world.shake_ticks + 2) // 4) if moving else 0
        if world.shake_ticks % 2:
            amount = -amount
        dx, dy = world.shake_dir
        self.canvas.fill(colors.deep)
        self.canvas.blit(self._scene, (round(dx * amount), round(dy * amount)))
        portal = False
        if game.death_pose is not None:
            self._death_shade(game, moving)
        else:
            if not self._connected_arrival:
                portal = self._cues.reveal(self.canvas, game, self._spawn)
            if not portal and moving and game.mode == "play" and game.transition_ticks:
                self._arrive(game, colors)
        self._hud(game, colors, portal=portal)
        if game.mode == "play" and not game.debug:
            self._cue_labels(game)

    def _passage(self, game: CampaignViewModel) -> None:
        passage = game.passage
        assert passage is not None
        motion = self._motion(game)
        if not self._passage_view.ready(passage):
            source = self._room_scene(passage.source_room, passage.source_world, motion)
            self._cues.room(self._scene, game, _mix(source.edge, PAPER, 0.24))
            source_plate = self._scene.copy()
            target = self._room_scene(passage.target_room, passage.target_world, motion)
            self._passage_view.prepare(
                passage, source_plate, self._scene.copy(), (source.deep, source.shell, source.edge),
                (target.deep, target.shell, target.edge), passage_backdrop(passage.target_room.chapter),
            )
        self._passage_view.draw(self.canvas, passage, motion, _drone)
        if game.mode == "log":
            return

        alpha = round(185 * min(1.0, passage.progress * 12, (1 - passage.progress) * 12)) if motion else 185
        if not alpha:
            return
        if passage.link.kind == "chapter":
            chapter = passage.target_room.chapter - 1
            self._shade(alpha, pygame.Rect(0, 0, WIDTH, 43))
            self._text(CHAPTER_SUBTITLES[chapter], 13, 7, color=BRASS, font=self._caption)
            self._text(game.chapters[chapter], 12, 19, font=self._head, width=297)
        else:
            self._shade(alpha, pygame.Rect(0, 0, WIDTH, 17))
            self._text(passage.link.label, 11, 2, width=150, color=BRASS)
            self._right(passage.target_room.title, 308, 4)
        if passage.dialogue:
            self._shade(min(230, alpha + 32), pygame.Rect(0, 134, WIDTH, 46))
            pygame.draw.line(self.canvas, GOLD, (12, 134), (39, 134))
            for index, (speaker, line) in enumerate(passage.dialogue):
                y = 141 + 16 * index
                self._text(speaker, 12, y + 2, color=BRASS, font=self._caption, width=68)
                self._text(line, 86, y, width=224)
        elif passage.link.kind == "chapter":
            self._shade(alpha, pygame.Rect(0, 156, WIDTH, 24))
            self._text(passage.link.caption, 12, 161, color=MUTED, width=297)

    def _silt(self, ticks: int, colors: Water) -> None:
        shade = _mix(colors.haze, colors.surface, 0.2)
        for particle in range(18):
            x = (particle * 67 + ticks // (15 + particle % 5)) % WIDTH
            y = (particle * 47 - ticks // (9 + particle % 4)) % HEIGHT
            if y > 22:
                self._scene.set_at((x, y), shade)

    def _current(self, x: int, y: int, ticks: int) -> None:
        self._scene.blit(self._stream, (x, y))
        offset = (3 + x // TILE_SIZE - ticks // 5) % TILE_SIZE
        if 0 < offset < 6:
            py = y + offset
            pygame.draw.lines(self._scene, CURRENT, False, ((x + 1, py + 2), (x + 3, py), (x + 5, py + 2)))

    def _entity(self, tile: str, x: int, y: int, world: LevelViewModel, colors: Water, ticks: int) -> None:
        target = self._scene
        col, row = x // TILE_SIZE, y // TILE_SIZE
        cx, cy = x + 4, y + 4
        if tile == "^":
            pygame.draw.polygon(target, HAZARD, ((x, y + 7), (cx, y + 1), (x + 7, y + 7)))
            pygame.draw.line(target, (138, 83, 64), (x, y + 7), (x + 7, y + 7))
        elif tile == "P":
            pygame.draw.line(target, colors.edge, (x + 1, y + 7), (x + 6, y + 7))
        elif tile == "%" and (col, row) not in world.broken:
            pygame.draw.rect(target, colors.seam, (x, y, 8, 8))
            pygame.draw.rect(target, GOLD, (x, y, 8, 8), 1)
            pygame.draw.lines(target, BRASS, False, ((x + 3, y), (x + 5, cy), (x + 2, cy + 1), (x + 4, y + 7)))
        elif tile == "B":
            armed = world.required_techniques <= world.used_techniques
            pygame.draw.arc(target, GOLD if armed else colors.line, (x - 4, y - 4, 17, 17), 0.3, 2.7, 1)
            pygame.draw.polygon(target, colors.edge, ((x - 2, y + 8), (x, y + 4), (x + 8, y + 4), (x + 10, y + 8)))
            _diamond(target, cx, cy - 1, 4, BRASS if armed else colors.edge, 0 if armed else 1)
            if armed:
                target.set_at((cx, cy - 2), PAPER)
            else:
                pygame.draw.line(target, colors.edge, (cx - 1, cy), (cx + 1, cy))
        elif tile in PICKUP_TILES:
            kind = PICKUP_TILES[tile]
            collected = world.fragments if kind == "fragment" else world.collected_pickups.get(kind, ())
            if (col, row) not in collected:
                bob = ticks // 18 % 2 if kind in {"fragment", "core"} else 0
                draw_pickup(target, kind, cx, cy - bob)
        elif tile == "Q":
            self._charge_rig(x, y, world, colors)
        elif tile == "E":
            ready = world.relay_ready(col, row)
            pygame.draw.rect(target, colors.seam, (x, y, 8, 8))
            _diamond(target, cx, cy, 3, BRASS if ready else colors.edge, 0 if ready else 1)
            if ready:
                pygame.draw.line(target, BLACK, (cx + 1, cy - 2), (cx - 1, cy + 2))
        elif tile == "J":
            pygame.draw.rect(target, GOLD, (x, y + 6, 8, 2))
            pygame.draw.lines(target, BRASS, False, ((x + 2, cy + 1), (cx, y + 1), (x + 6, cy + 1)))
            if ticks and ticks // 4 % 3:
                target.set_at((cx, y - 2 - ticks // 3 % 4), BRASS)
        elif tile == "o":
            pygame.draw.line(target, GOLD, (cx, cy + 2), (cx, y + 7))
            pygame.draw.line(target, BRASS, (cx - 1, cy + 1), (cx + 1, cy + 1))
        elif tile == "~":
            pygame.draw.lines(target, colors.edge, False, ((x + 1, cy + 1), (cx, cy + 4), (x + 6, cy + 1)))
        elif tile in "L?!":
            self._interactable(tile, x, y, world, colors, ticks)

    def _charge_rig(self, x: int, y: int, world: LevelViewModel, colors: Water) -> None:
        cell = x // TILE_SIZE, y // TILE_SIZE
        active = world.charge_at == cell
        nearby = world.near_charge_at == cell
        cx, cy = x + 4, y + 4
        status = BRASS if active or nearby else colors.edge
        pygame.draw.polygon(self._scene, colors.seam, ((x - 2, y + 7), (x, y + 3),
                                                     (x + 8, y + 3), (x + 10, y + 7)))
        pygame.draw.lines(self._scene, status, False, ((x - 2, y + 7), (x, y + 3), (x + 8, y + 3), (x + 10, y + 7)))
        _diamond(self._scene, cx, cy - 3, 3, status)
        if active:
            pygame.draw.line(self._scene, colors.line, (x - 2, y - 5), (x + 10, y - 5))
            filled = round(12 * world.charge_ticks / CHARGE_RIG_TICKS)
            if filled:
                pygame.draw.line(self._scene, PAPER if filled == 12 else BRASS,
                                 (x - 2, y - 5), (x - 2 + filled, y - 5))

    def _interactable(self, tile: str, x: int, y: int, world: LevelViewModel, colors: Water, ticks: int) -> None:
        target = self._scene
        cell = x // TILE_SIZE, y // TILE_SIZE
        active = world.near_secret_at
        cx, cy = x + 4, y + 4
        if tile == "L":
            active = world.near_log_at if active is None else None
            pygame.draw.rect(target, colors.seam, (x + 1, y, 6, 8))
            pygame.draw.rect(target, colors.edge, (x + 1, y, 6, 8), 1)
            pygame.draw.line(target, BRASS, (x + 3, y + 2), (x + 5, y + 2))
            target.set_at((x + 3, y + 4), colors.edge)
        elif tile == "?":
            pygame.draw.arc(target, colors.edge, (x, y - 2, 8, 12), 0, tau, 1)
            _diamond(target, cx, cy, 1, GOLD)
        else:
            if active is None and world.near_log_at is None:
                active = getattr(world, "near_echo_at", None)
            pygame.draw.circle(target, colors.edge, (cx, cy), 2, 1)
            pygame.draw.line(target, colors.edge, (cx, cy + 2), (cx, y + 7))
            self._echo(target, cx, cy, world, cell, ticks)
        if active == cell:
            pygame.draw.line(target, BRASS, (x + 2, y - 3), (x + 6, y - 3))

    @staticmethod
    def _echo(target: pygame.Surface, x: int, y: int, world: LevelViewModel, cell: Point, ticks: int) -> None:
        remaining = getattr(world, "echo_ticks", 0)
        if not remaining or getattr(world, "echo_at", None) != cell:
            return
        if not ticks:
            _diamond(target, x, y - 6, 2, BRASS)
            return
        elapsed = ECHO_TICKS - remaining
        for pulse in ECHO_PULSE_TICKS:
            phase = elapsed - pulse
            if 0 <= phase < 12:
                pygame.draw.circle(target, GOLD if phase > 6 else BRASS, (x, y - 3), 6 + phase // 2, 1)

    def _effects(self, world: LevelViewModel, colors: Water) -> None:
        tick = world.elapsed_ticks
        step = world.identity, tick
        if self._last_effect and (self._last_effect[0] != world.identity or tick < self._last_effect[1]):
            self._particles.clear()
        if step != self._last_effect:
            self._last_effect = step
            rng = Random(tick * 29 + int(world.player.x))
            player = world.player
            x = player.x + player.w / 2
            for event in dict.fromkeys(world.events):
                if event not in {"dash", "jump", "wall_jump", "land", "jet"}:
                    continue
                y = player.y + (player.h - 1 if event in {"land", "jet", "jump"} else 5)
                count = 3 if event in {"land", "jump", "wall_jump"} else 6
                self._particles.extend(
                    Particle(event, x, y, rng.uniform(-1.1, 1.1), rng.uniform(-0.85, 0.15), tick,
                             rng.randrange(8, 16)) for _ in range(count)
                )
        self._particles = [particle for particle in self._particles if tick - particle.tick < particle.life]
        for particle in self._particles:
            age = tick - particle.tick
            px = round(particle.x + particle.vx * age)
            py = round(particle.y + particle.vy * age + 0.017 * age * age)
            if -2 <= px < WIDTH and -2 <= py < HEIGHT:
                color = GOLD if particle.event == "jet" else colors.edge
                pygame.draw.rect(self._scene, color, (px, py, 2 if age < 5 else 1, 1))

    def _cue_labels(self, game: CampaignViewModel) -> None:
        pickup = self._cues.latest_local(game, PICKUPS)
        if pickup is not None:
            age = game.ticks - pickup.tick
            rise = min(7, age // 4) if game.presentation_motion else 0
            x = min(WIDTH - 20, round(pickup.cue.x + 7))
            y = max(28, round(pickup.cue.y - 11 - rise))
            self._text("+1", x, y, color=PICKUPS[pickup.cue.kind][1], font=self._caption)
        if game.room.advanced:
            event = self._cues.latest_local(game, _TECHNIQUE_NAMES)
            if event is not None:
                label = _TECHNIQUE_NAMES[event.cue.kind]
                width = self._caption.size(label)[0]
                x = min(WIDTH - width - 4, max(4, round(event.cue.x - width / 2)))
                y = max(28, round(event.cue.y - 18))
                self._text(label, x, y, color=BRASS, font=self._caption)

    def _technique_marks(self, game: CampaignViewModel, x: int, y: int) -> None:
        required = game.world.required_techniques
        marks = ((technique, label) for technique, label in _TECHNIQUE_MARKS.items() if technique in required)
        for index, (technique, label) in enumerate(marks):
            left = x + index * 10
            active = technique in game.attempt_moves
            color = BRASS if active else FOG
            self._text(label, left, y, color=color, font=self._caption)
            pygame.draw.line(self.canvas, color, (left, y + 8), (left + 3, y + 8))

    def _pilot(self, game: CampaignViewModel, moving: bool, colors: Water) -> None:
        world = game.world
        player = world.player
        x, y = round(player.x + player.w / 2), round(player.y + player.h)
        pose = 0
        if moving and world.jump_flash_ticks:
            pose = 1
        elif moving and any(part.event == "land" and world.elapsed_ticks - part.tick < 4 for part in self._particles):
            pose = -1
        if moving:
            for index, (tx, ty) in enumerate(world.trail):
                pygame.draw.rect(self._scene, GOLD if index > 3 else colors.edge,
                                 (round(tx) + 2, round(ty) + 5, 2 + index // 2, 1))
        if player.state == "dash":
            dx, dy = world.shake_dir
            pygame.draw.line(self._scene, BRASS, (x - round(4 * dx), y - 5 - round(4 * dy)),
                             (x - round(9 * dx), y - 5 - round(9 * dy)), 1)
        elif player.state == "climb":
            grip_x = x + player.facing * 5
            pygame.draw.line(self._scene, colors.edge, (grip_x, y - 4), (grip_x, y - 7))
        _drone(self._scene, x, y, player.facing, player.dash_ready, pose)
        if game.debug:
            pygame.draw.rect(self._scene, BRASS, (round(player.x), round(player.y), player.w, player.h), 1)

    def _death_pilot(self, game: CampaignViewModel, moving: bool, colors: Water) -> None:
        pose = game.death_pose
        player = game.world.player
        assert pose is not None
        x = min(WIDTH - 7, max(7, round(pose.x + player.w / 2)))
        y = min(HEIGHT - 6, max(12, round(pose.y + player.h)))
        age = game.death_ticks
        if not moving:
            _drone(self._scene, x, y, pose.facing, False, -1)
            _diamond(self._scene, x, y - 7, 8, GOLD, 1)
            return
        if age >= game.death_duration - 9:
            self._pilot(game, False, colors)
            return
        if age > 12:
            return

        drop = max(0, age - 3)
        sole = min(HEIGHT + 6, y + round(drop * drop * 0.22))
        _drone(self._scene, x + round(drop * pose.facing / 4), sole, pose.facing, False, -1)
        for index in range(8):
            angle = (index + 0.3) * tau / 8
            drift = 4 + age * (0.7 + index % 3 / 7)
            spark_x = round(x + cos(angle) * drift)
            spark_y = round(y - 5 + sin(angle) * drift + age * age / 34)
            pygame.draw.rect(self._scene, BRASS if index % 3 == 0 else GOLD,
                             (spark_x, spark_y, 2 if age < 5 else 1, 1))

    def _death_shade(self, game: CampaignViewModel, moving: bool) -> None:
        age = game.death_ticks
        reveal = game.death_duration - 9
        if not moving:
            alpha = 100
        elif age < reveal:
            alpha = round(255 * min(1, max(0, (age - 7) / 9)))
        else:
            alpha = round(255 * (1 - (age - reveal) / 9) ** 2)
        if alpha:
            self._shade(alpha)
        if game.mode == "death" and (not moving or 5 <= age < reveal):
            width = self._head.size("Signal lost")[0]
            self._text("Signal lost", (WIDTH - width) // 2, 73, font=self._head)
            label = "Returning to the launch point"
            width = self._font.size(label)[0]
            self._text(label, (WIDTH - width) // 2, 102, color=MUTED)

    def _arrive(self, game: CampaignViewModel, colors: Water) -> None:
        kind = getattr(game, "transition_kind", "room")
        duration = max(1, getattr(game, "transition_duration", 14))
        progress = 1 - min(1, game.transition_ticks / duration)
        fraction = 1 - (1 - progress) ** 2
        if kind == "resume":
            self._shade(round(70 * (1 - fraction)))
        else:
            gap = round(40 * fraction)
            edge = 40 - gap
            if edge > 0:
                self._shade(108, pygame.Rect(0, 0, WIDTH, edge))
                self._shade(108, pygame.Rect(0, HEIGHT - edge, WIDTH, edge))
            sweep = round(WIDTH * fraction)
            pygame.draw.line(self.canvas, _mix(colors.deep, colors.edge, 0.35 * (1 - progress)),
                             (sweep, edge), (sweep, HEIGHT - edge))

    @staticmethod
    def _guidance(game: CampaignViewModel) -> str:
        key = game.key_label("interact")
        if game.world.near_secret:
            return f"{key}  Investigate passage"
        if game.world.near_log:
            return f"{key}  Listen to the terminal"
        if getattr(game.world, "echo_ticks", 0):
            return "Three contacts. A reply."
        if getattr(game.world, "near_echo", False):
            return f"{key}  Ping the hydrophone"
        if game.world.charge_at is not None and game.world.charge_ticks >= CHARGE_RIG_TICKS:
            return f"Release {game.key_label('dash')} to launch."
        if game.notice:
            return game.notice
        if game.world.near_charge or game.world.charge_at is not None:
            return f"Hold {game.key_label('dash')} until the rig fills."
        practice = game.room.advanced and game.room.track != "hadal"
        return game.room.hint if game.world.player.y >= 33 and (practice or game.world.elapsed_ticks < 220) else ""

    def _hud(self, game: CampaignViewModel, colors: Water, *, portal: bool = False) -> None:
        world = game.world
        self._shade(192, pygame.Rect(0, 0, WIDTH, 15))
        pygame.draw.line(self.canvas, colors.line, (9, 14), (311, 14))
        self._text(game.room.title, 9, 1, width=113)
        if world.required_techniques:
            self._technique_marks(game, 92, 2)
        self._text(_time(game.run_ticks), 126, 2, color=MUTED, font=self._caption)
        ready = world.player.dash_ready
        _diamond(self.canvas, 173, 7, 4, BRASS if ready else MUTED, 0 if ready else 1)
        grip = min(20, max(0, round(20 * world.player.energy / MAX_ENERGY)))
        pygame.draw.line(self.canvas, colors.edge, (185, 8), (205, 8))
        if grip:
            pygame.draw.line(self.canvas, BRASS if grip < 4 else MUTED, (185, 7), (185 + grip, 7))
        self._right(f"F{len(game.progress.fragments)}  Archive {game.collection_count}/{game.collection_total}  Loss{game.run_deaths}",
                    310, 2)
        if game.mode != "play":
            if portal and game.mode == "log":
                self._text("Hidden channel opened", 9, 17, color=BRASS)
            return
        if game.debug:
            self._debug(world)
            return
        guide = "Hidden channel opened" if portal else self._guidance(game)
        if guide:
            interactive = guide.startswith(f"{game.key_label('interact')}  ")
            pickup = self._cues.latest_local(game, PICKUPS) if guide.endswith(" recovered.") else None
            label_width = self._font.size(guide)[0] + (23 if pickup is not None else 10)
            self._shade(168, pygame.Rect(5, 16, min(WIDTH - 10, label_width), 14))
            if pickup is not None:
                kind = pickup.cue.kind
                draw_pickup(self.canvas, kind, 14, 23)
                self._text(guide, 24, 17, color=PICKUPS[kind][1], width=282)
            else:
                self._text(guide, 9, 17, color=BRASS if interactive or portal else MUTED, width=297)
        if world.elapsed_ticks < 220 and game.room.id == "dock":
            self._right("Esc pause", 311, 169)

    def _debug(self, world: LevelViewModel) -> None:
        player = world.player
        area = pygame.Rect(8, 19, 182, 39)
        self._shade(235, area)
        pygame.draw.rect(self.canvas, FOG, area, 1)
        self._text(f"{player.state}  VX {player.vx:+.0f}  VY {player.vy:+.0f}", 13, 23,
                   color=BRASS, font=self._caption)
        self._text(f"Dash {world.dash_ticks}  Freeze {world.freeze_ticks}  Cooldown {world.dash_cooldown}",
                   13, 34, font=self._caption)
        self._text(f"Jump buffer {world.jump_buffer_ticks}  Edge grace {world.coyote_ticks}",
                   13, 45, font=self._caption)

    def _pause(self, game: CampaignViewModel) -> None:
        self._shade(211)
        self._text("Dive paused", 36, 30, font=self._head)
        context = game.passage.link.label if game.passage is not None else game.room.title
        self._text(context, 38, 63, color=MUTED, width=243)
        pygame.draw.line(self.canvas, FOG, (38, 82), (281, 82))
        self._command("Enter / Esc", "Resume", 38, 94, primary=True)
        self._command("Tab", "Sector chart", 38, 119)
        self._command("J", "Archive", 147, 119)
        self._command("O", "Settings", 224, 119)
        roles = (("jump", "Jump"), ("dash", "Dash"), ("grab", "Grab"),
                 ("interact", "Use"), ("restart", "Reset"))
        bindings = "  ".join(f"{game.key_label(action)} {label}" for action, label in roles)
        for offset, line in enumerate(self._wrap(bindings, self._caption, 244)):
            self._text(line, 38, 140 + offset * 9, color=MUTED, font=self._caption)
        self._shortcuts(game, 164)

    def _radio(self, game: CampaignViewModel) -> None:
        self._shade(63 if self._arrival_radio else 157)
        beacon = self._cues.local(game, "win")
        if beacon is not None:
            self._cues.beacon(self.canvas, beacon, game.ticks, game.presentation_motion)
        speaker, text = game.story[game.story_index]
        font = self._body
        lines = self._wrap(text, font, 267)
        if len(lines) > 5:
            font = self._font
            lines = self._wrap(text, font, 267)
        leading = font.get_linesize() + 1
        if self._arrival_radio:
            font = self._font
            lines = self._wrap(text, font, 267)
            leading = font.get_linesize()
            top = 32
            text_top = top + 30
            footer = text_top + len(lines) * leading + 6
            bottom = min(HEIGHT, footer + 17)
        else:
            top = min(87, 100 - (len(lines) - 1) * leading)
            text_top = top + 38
            footer = 160
            bottom = HEIGHT
        self._shade(249, pygame.Rect(0, top, WIDTH, bottom - top))
        pygame.draw.line(self.canvas, FOG, (16, top), (303, top))
        pygame.draw.line(self.canvas, GOLD, (16, top), (43, top))
        self._text(game.story_heading, 21, top + 6, color=MUTED, font=self._caption, width=222)
        self._text(speaker, 20, top + 19, color=BRASS, width=232)
        self._right(f"{game.story_index + 1}/{len(game.story)}", 302, top + 6)
        drift = 0 if not self._motion(game) else game.ticks // 7
        for index in range(11):
            amplitude = 1 + round(abs(sin((index + drift) * 0.9)) * (1 + index % 3))
            x = 268 + index * 3
            center = top + 26
            pygame.draw.line(self.canvas, GOLD, (x, center - amplitude), (x, center + amplitude))
        for index, line in enumerate(lines):
            self._text(line, 20, text_top + index * leading, font=font)
        self._command(f"Enter / {game.key_label('interact')}",
                      "Next" if game.story_index + 1 < len(game.story) else "Close", 20, footer, primary=True)
        if game.using_archive and game.collection_complete:
            self._command("J", "View art", 153, footer)
        self._command("Esc", "Close", 240, footer)

    def _archive_reward(self, game: CampaignViewModel) -> None:
        self._archive_art.draw(self.canvas, game.ticks - self._mode_tick, self._motion(game))
        pygame.draw.line(self.canvas, GOLD, (18, 19), (46, 19))
        self._text("Archive", 16, 25, font=self._head)
        self._text("complete", 16, 46, font=self._head)
        self._text("All records recovered.", 18, 76, color=MUTED, font=self._body)
        self._text(f"{game.collection_count} / {game.collection_total}", 18, 101, color=BRASS, font=self._body)
        for index, kind in enumerate(PICKUPS):
            draw_pickup(self.canvas, kind, 23 + 15 * index, 132)
        self._command("Enter / Esc", "Return", 18, 158, primary=True)

    def _clear(self, game: CampaignViewModel) -> None:
        self._shade(194)
        if self._motion(game):
            phase = min(1, (game.ticks - self._mode_tick) / 11)
            bar = round(20 * (1 - (1 - phase) ** 2))
            if bar:
                self._shade(127, pygame.Rect(0, 0, WIDTH, bar))
                self._shade(127, pygame.Rect(0, HEIGHT - bar, WIDTH, bar))
        beacon = self._cues.local(game, "win")
        if beacon is not None:
            self._cues.beacon(self.canvas, beacon, game.ticks, game.presentation_motion)
        _diamond(self.canvas, 34, 52, 6, BRASS, 1)
        self._text("Drill cleared" if game.room.advanced else "Signal recovered", 48, 34, font=self._head)
        self._text(game.room.title, 49, 71, color=MUTED, font=self._body)
        if game.world.required_techniques:
            self._technique_marks(game, 241, 77)
        pygame.draw.line(self.canvas, FOG, (49, 97), (273, 97))
        self._text(f"{_time(game.world.elapsed_ticks)}    Losses {game.world.deaths}", 49, 106, font=self._caption)
        if game.notice:
            self._text(game.notice, 49, 117, color=BRASS, font=self._caption, width=224)
        if game.room.advanced and game.next_advanced_room is None:
            self._command("Enter", "Return to chart", 49, 131, primary=True)
        else:
            self._command("Enter", "Next drill" if game.room.advanced else "Continue", 49, 131, primary=True)
            self._command("Tab", "Chart", 188, 131)

    def _ending(self, game: CampaignViewModel) -> None:
        self.canvas.blit(self._title_art, (0, 0))
        self._lamp_light(game.ticks, self._motion(game))
        hidden = game.progress.hidden_ending
        if hidden:
            self._text("A reply in", 16, 21, font=self._head)
            self._text("the dark", 16, 44, font=self._head)
            self._text("Nereid-3 answered the roll call.", 18, 73, color=MUTED)
        else:
            self._text("Signal restored", 16, 26, font=self._head)
            self._text("The station has a voice again.", 18, 65, color=MUTED)
        pygame.draw.line(self.canvas, GOLD, (18, 90), (56, 90))
        self._text(f"Dive time {_time(game.run_ticks)}", 18, 100, font=self._caption)
        self._text(f"{len(game.progress.fragments)} fragments   {game.run_deaths} losses", 18, 119, color=MUTED, font=self._caption)
        self._text(f"{len(game.progress.logs)} logs   {len(game.progress.secrets)} side channels", 18, 134, color=MUTED, font=self._caption)
        self._command("Enter", "Sector chart", 18, 158, primary=True)
        self._command("Esc", "Return", 147, 158)
