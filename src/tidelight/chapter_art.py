"""Static pixel scenery for the three main TideLight interiors."""

from collections.abc import Callable
from dataclasses import dataclass
from math import cos, pi, sin
from random import Random

import pygame


Color = tuple[int, int, int]
Point = tuple[int, int]
_ROOM_SIZE = (320, 180)


@dataclass(frozen=True, slots=True)
class Ambient:
    upper: Color
    lower: Color
    hull: Color
    plate: Color
    seam: Color
    accent: Color


_AMBIENT = (
    Ambient((47, 44, 34), (11, 22, 26), (26, 36, 38), (42, 52, 51), (67, 70, 59), (113, 91, 56)),
    Ambient((22, 53, 47), (8, 24, 24), (23, 42, 41), (33, 63, 54), (59, 86, 68), (109, 111, 65)),
    Ambient((31, 40, 70), (10, 16, 35), (23, 31, 55), (35, 52, 83), (63, 81, 120), (97, 117, 158)),
)


def _mix(a: Color, b: Color, strength: float) -> Color:
    return tuple(round(x + (y - x) * strength) for x, y in zip(a, b, strict=True))


def _ambient_plate(size: tuple[int, int], colors: Ambient, seed: int) -> pygame.Surface:
    width, height = size
    art = pygame.Surface(size)
    for y in range(height):
        shade = _mix(colors.upper, colors.lower, (y // 3) * 3 / height)
        pygame.draw.line(art, shade, (0, y), (width - 1, y))

    hull_shadow = _mix(colors.lower, colors.hull, 0.52)
    pygame.draw.polygon(art, hull_shadow, ((0, height * 3 // 4), (width // 3, height * 2 // 3),
                                         (width * 2 // 3, height * 4 // 5), (width, height * 7 // 10),
                                         (width, height), (0, height)))
    pygame.draw.line(art, colors.hull, (0, 19), (width, 19), 3)
    pygame.draw.line(art, _mix(colors.upper, colors.seam, 0.22), (0, 21), (width, 21))
    fleck = _mix(colors.hull, colors.seam, 0.27)
    rng = Random(seed)
    for _ in range(width // 3):
        art.set_at((rng.randrange(width), rng.randrange(min(24, height - 1), height)), fleck)
    return art


def _panel(art: pygame.Surface, p: Ambient, rect: pygame.Rect, *, ribs: int = 0) -> None:
    pygame.draw.rect(art, p.hull, rect.move(3, 4))
    pygame.draw.rect(art, p.plate, rect)
    pygame.draw.line(art, p.seam, rect.topleft, (rect.right - 1, rect.top))
    pygame.draw.line(art, _mix(p.seam, p.plate, 0.36), rect.topleft, (rect.left, rect.bottom - 1))
    inner = rect.inflate(-8, -8)
    pygame.draw.rect(art, p.hull, inner, 1)
    for index in range(ribs):
        x = inner.x + (index + 1) * inner.width // (ribs + 1)
        pygame.draw.line(art, p.hull, (x, inner.y + 1), (x, inner.bottom - 2), 2)


def _rail(art: pygame.Surface, p: Ambient, left: int, right: int, y: int) -> None:
    pygame.draw.line(art, p.hull, (left, y + 9), (right, y + 9), 5)
    pygame.draw.line(art, p.seam, (left, y), (right, y), 2)
    for x in range(left, right - 8, 22):
        pygame.draw.line(art, p.plate, (x, y + 2), (x, y + 9))
        pygame.draw.line(art, p.plate, (x, y + 12), (x + 9, y + 22))


def _cargo(art: pygame.Surface, p: Ambient, x: int, y: int, w: int, h: int) -> None:
    rect = pygame.Rect(x, y, w, h)
    _panel(art, p, rect, ribs=2)
    pygame.draw.line(art, p.plate, (x + 7, y + 6), (rect.right - 6, rect.bottom - 6), 2)
    pygame.draw.line(art, p.seam, (x + 7, y + 6), (rect.right - 6, rect.bottom - 6))
    pygame.draw.rect(art, p.accent, (x + 5, y + 6, 7, 3))


def _lamp(art: pygame.Surface, p: Ambient, x: int, y: int, width: int) -> None:
    glow = _mix(p.upper, p.accent, 0.21)
    pygame.draw.polygon(art, glow, ((x - width, y), (x + width, y),
                                  (x + width * 2, y + 31), (x - width * 2, y + 31)))
    pygame.draw.rect(art, p.hull, (x - width - 2, y - 4, width * 2 + 4, 5))
    pygame.draw.line(art, p.accent, (x - width + 2, y), (x + width - 2, y))


def _pipe(art: pygame.Surface, p: Ambient, points: tuple[Point, ...], diameter: int) -> None:
    pygame.draw.lines(art, p.hull, False, points, diameter + 3)
    pygame.draw.lines(art, p.plate, False, points, diameter)
    pygame.draw.lines(art, p.seam, False, tuple((x, y - 2) for x, y in points))
    for x, y in points[1:-1]:
        pygame.draw.rect(art, p.hull, (x - diameter // 2, y - 2, diameter, 4))
        pygame.draw.line(art, p.seam, (x - diameter // 2, y - 2), (x + diameter // 2, y - 2))


def _gauge(art: pygame.Surface, p: Ambient, x: int, y: int, radius: int, reading: float) -> None:
    pygame.draw.circle(art, p.hull, (x + 2, y + 3), radius + 3)
    pygame.draw.circle(art, p.plate, (x, y), radius)
    pygame.draw.circle(art, p.seam, (x, y), radius, 2)
    for i in range(5):
        angle = pi * (1.13 + i * 0.19)
        notch = (x + round(cos(angle) * (radius - 4)), y + round(sin(angle) * (radius - 4)))
        art.set_at(notch, p.accent)
    angle = pi * (1.18 + reading * 0.68)
    end = (x + round((radius - 5) * cos(angle)), y + round((radius - 5) * sin(angle)))
    pygame.draw.line(art, p.accent, (x, y), end)
    pygame.draw.circle(art, p.seam, (x, y), 2)


def _vessel(art: pygame.Surface, p: Ambient, x: int, y: int, w: int, h: int) -> None:
    rect = pygame.Rect(x, y, w, h)
    pygame.draw.rect(art, p.hull, rect.move(4, 5), border_radius=6)
    pygame.draw.rect(art, p.plate, rect, border_radius=6)
    pygame.draw.rect(art, p.seam, rect, 1, border_radius=6)
    for offset in (9, h - 12):
        pygame.draw.rect(art, p.hull, (x - 2, y + offset, w + 4, 5))
        pygame.draw.line(art, p.seam, (x + 1, y + offset), (x + w - 1, y + offset))


def _lens(art: pygame.Surface, p: Ambient, x: int, y: int, w: int, h: int) -> None:
    rim = pygame.Rect(x, y, w, h)
    pygame.draw.ellipse(art, p.hull, rim.move(4, 3))
    pygame.draw.ellipse(art, p.plate, rim)
    pygame.draw.ellipse(art, p.seam, rim, 2)
    pygame.draw.ellipse(art, _mix(p.lower, p.seam, 0.64), rim.inflate(-7, -9), 1)
    pygame.draw.arc(art, p.accent, rim.inflate(-12, -12), 0.51, 2.08, 1)
    pygame.draw.line(art, p.seam, (rim.centerx - 5, rim.centery), (rim.centerx + 4, rim.centery))


def _dish(art: pygame.Surface, p: Ambient, x: int, y: int, radius: int, left: bool = False) -> None:
    direction = -1 if left else 1
    points = [(x + round(cos(angle) * radius) * direction, y + round(sin(angle) * radius))
              for angle in (1.6, 1.85, 2.1, 2.35, 2.6, 2.85, 3.1, 3.35, 3.6, 3.85, 4.1, 4.35, 4.6)]
    pygame.draw.polygon(art, p.hull, [*points, (x + direction * 5, y)])
    pygame.draw.lines(art, p.seam, False, points, 2)
    for point in (points[2], points[6], points[10]):
        pygame.draw.line(art, p.plate, point, (x + direction * 9, y))
    pygame.draw.line(art, p.seam, (x - direction * 11, y), (x + direction * 12, y), 2)
    pygame.draw.line(art, p.hull, (x, y + 2), (x, y + radius + 24), 4)


def _draw_dock(art: pygame.Surface, p: Ambient) -> None:
    _lamp(art, p, 104, 35, 23)
    _lamp(art, p, 241, 41, 16)
    _panel(art, p, pygame.Rect(198, 47, 91, 58), ribs=1)
    pygame.draw.rect(art, p.hull, (205, 53, 76, 7))
    _rail(art, p, 21, 185, 66)
    pygame.draw.line(art, p.seam, (103, 65), (103, 89))
    _cargo(art, p, 85, 91, 43, 28)
    _cargo(art, p, 44, 114, 30, 20)
    _cargo(art, p, 125, 122, 40, 21)


def _draw_intake(art: pygame.Surface, p: Ambient) -> None:
    _lamp(art, p, 59, 39, 18)
    _rail(art, p, 128, 291, 46)
    _panel(art, p, pygame.Rect(111, 76, 138, 49), ribs=7)
    pygame.draw.line(art, p.seam, (116, 107), (242, 107))
    for x in (50, 62, 74):
        pygame.draw.line(art, p.hull, (x, 63), (x, 90), 2)
    _cargo(art, p, 40, 91, 43, 28)
    _cargo(art, p, 260, 93, 27, 19)


def _draw_plenum(art: pygame.Surface, p: Ambient) -> None:
    _lamp(art, p, 226, 34, 27)
    _rail(art, p, 15, 154, 58)
    _rail(art, p, 181, 304, 50)
    _panel(art, p, pygame.Rect(184, 35, 96, 25), ribs=5)
    pygame.draw.line(art, p.hull, (134, 62), (134, 121), 4)
    _cargo(art, p, 84, 95, 34, 31)
    _cargo(art, p, 54, 114, 27, 17)


def _draw_service(art: pygame.Surface, p: Ambient) -> None:
    _lamp(art, p, 88, 37, 11)
    _panel(art, p, pygame.Rect(32, 54, 103, 64), ribs=1)
    pygame.draw.line(art, p.accent, (76, 62), (83, 62), 2)
    _rail(art, p, 167, 305, 57)
    _cargo(art, p, 204, 82, 27, 41)
    _cargo(art, p, 231, 84, 27, 39)
    pygame.draw.rect(art, p.hull, (265, 66, 16, 62), 2)


def _draw_vent(art: pygame.Surface, p: Ambient) -> None:
    _pipe(art, p, ((15, 109), (15, 62), (106, 62), (106, 43), (265, 43)), 11)
    _vessel(art, p, 186, 48, 52, 66)
    _vessel(art, p, 239, 60, 33, 52)
    _gauge(art, p, 68, 78, 15, 0.71)
    _gauge(art, p, 94, 79, 8, 0.27)
    _pipe(art, p, ((189, 91), (154, 91), (154, 124), (118, 124)), 7)


def _draw_upwell(art: pygame.Surface, p: Ambient) -> None:
    _pipe(art, p, ((29, 72), (71, 72), (71, 33), (171, 33), (171, 120)), 8)
    _panel(art, p, pygame.Rect(199, 32, 83, 51))
    for index, y in enumerate((69, 53, 63)):
        x = 211 + index * 23
        pygame.draw.rect(art, p.hull, (x - 3, 40, 12, 34))
        pygame.draw.rect(art, _mix(p.plate, p.accent, 0.34), (x, y, 6, 75 - y))
    _gauge(art, p, 71, 87, 14, 0.43)


def _draw_grid(art: pygame.Surface, p: Ambient) -> None:
    _pipe(art, p, ((14, 69), (102, 69), (102, 50), (294, 50)), 7)
    for index, x in enumerate((122, 162, 202, 242, 282)):
        _panel(art, p, pygame.Rect(x - 13, 55, 26, 32))
        _gauge(art, p, x, 69, 7, (index * 3 % 11) / 11)
    _vessel(art, p, 28, 63, 44, 48)


def _draw_turbine(art: pygame.Surface, p: Ambient) -> None:
    _pipe(art, p, ((22, 81), (72, 81), (72, 50), (197, 50)), 11)
    _pipe(art, p, ((217, 50), (275, 50), (275, 92), (306, 92)), 8)
    _gauge(art, p, 196, 67, 32, 0.59)
    for i in range(4):
        angle = pi * (i / 2 + 0.18)
        a = (196 + round(cos(angle) * 9), 67 + round(sin(angle) * 9))
        b = (196 + round(cos(angle + 0.32) * 21), 67 + round(sin(angle + 0.32) * 21))
        c = (196 + round(cos(angle + 0.78) * 24), 67 + round(sin(angle + 0.78) * 24))
        pygame.draw.polygon(art, p.hull, (a, b, c))
        pygame.draw.line(art, p.seam, a, b)
    _vessel(art, p, 264, 84, 28, 37)


def _receiver_silhouette(art: pygame.Surface, p: Ambient, x: int, y: int, radius: int) -> None:
    """Repeat the six-rib receiver behind the paths and room objectives."""
    rim = _mix(p.hull, p.accent, 0.39)
    rim_height = radius * 2 // 3
    pygame.draw.ellipse(art, p.hull, (x - radius, y - rim_height, 2 * radius + 1, 2 * rim_height + 1))
    pygame.draw.ellipse(art, rim, (x - radius, y - rim_height, 2 * radius + 1, 2 * rim_height + 1), 1)
    for rib in range(6):
        angle = pi * rib / 3
        start = (x + round(cos(angle) * 4), y + round(sin(angle) * 3))
        end = (x + round(cos(angle) * (radius - 2)), y + round(sin(angle) * (rim_height - 1)))
        pygame.draw.line(art, rim, start, end)
    glass = _mix(p.hull, (140, 109, 65), 0.43)
    pygame.draw.ellipse(art, glass, (x - 4, y - 3, 9, 7))


def _draw_vault(art: pygame.Surface, p: Ambient) -> None:
    for x in (23, 49, 77, 210, 241, 272):
        _panel(art, p, pygame.Rect(x, 54, 20, 68))
        for y in (65, 80, 96):
            pygame.draw.line(art, p.seam, (x + 4, y), (x + 15, y))
    _lens(art, p, 163, 38, 88, 43)
    _receiver_silhouette(art, p, 192, 57, 11)
    pygame.draw.line(art, p.hull, (204, 75), (204, 134), 4)


def _draw_breakwater(art: pygame.Surface, p: Ambient) -> None:
    panes = ((0, 29), (164, 29), (222, 58), (222, 99), (0, 129))
    pygame.draw.polygon(art, p.hull, panes)
    pygame.draw.lines(art, p.seam, False, panes, 2)
    pygame.draw.polygon(art, p.plate, ((0, 109), (53, 94), (113, 99), (169, 82), (222, 96), (0, 129)))
    _lens(art, p, 45, 41, 73, 40)
    _receiver_silhouette(art, p, 162, 62, 14)
    _dish(art, p, 205, 66, 23, left=True)
    for radius in (19, 26, 34):
        pygame.draw.arc(art, _mix(p.plate, p.accent, 0.31), (224 - radius, 66 - radius, radius * 2, radius * 2), -0.55, 0.55)


def _draw_spire(art: pygame.Surface, p: Ambient) -> None:
    mast = ((151, 146), (177, 32), (183, 24), (198, 146))
    pygame.draw.polygon(art, p.hull, mast)
    pygame.draw.lines(art, p.seam, False, mast)
    for y, left, right in ((48, 156, 203), (70, 140, 225), (94, 120, 247)):
        pygame.draw.line(art, p.plate, (left, y + 3), (right, y + 3), 3)
        pygame.draw.line(art, p.seam, (left, y), (right, y))
        pygame.draw.line(art, p.seam, (left + 4, y), (left + 17, y - 13))
    _dish(art, p, 244, 65, 21)
    _lens(art, p, 34, 36, 66, 32)
    _receiver_silhouette(art, p, 64, 50, 15)


def _draw_beacon(art: pygame.Surface, p: Ambient) -> None:
    pygame.draw.polygon(art, _mix(p.hull, p.seam, 0.37), ((154, 62), (294, 30), (294, 77)))
    pygame.draw.polygon(art, p.hull, ((115, 144), (142, 43), (163, 38), (173, 54), (203, 144)))
    _lens(art, p, 137, 42, 40, 35)
    _dish(art, p, 105, 81, 27)
    _dish(art, p, 236, 88, 24, left=True)
    _receiver_silhouette(art, p, 219, 38, 17)
    for radius in (19, 27, 37):
        pygame.draw.arc(art, _mix(p.plate, p.accent, 0.55), (174 - radius, 58 - radius, radius * 2, radius * 2), -0.38, 0.58)


_ROOMS: dict[str, tuple[int, Callable[[pygame.Surface, Ambient], None]]] = {
    "dock": (1, _draw_dock), "intake": (1, _draw_intake),
    "plenum": (1, _draw_plenum), "service": (1, _draw_service),
    "vent": (2, _draw_vent), "upwell": (2, _draw_upwell),
    "grid": (2, _draw_grid), "turbine": (2, _draw_turbine),
    "vault": (3, _draw_vault), "breakwater": (3, _draw_breakwater),
    "spire": (3, _draw_spire), "beacon": (3, _draw_beacon),
}


def chapter_backdrop(room_id: str, size: tuple[int, int] = _ROOM_SIZE) -> pygame.Surface | None:
    """Paint one main room at low contrast, behind all gameplay shapes."""
    entry = _ROOMS.get(room_id)
    if entry is None:
        return None
    chapter, paint = entry
    colors = _AMBIENT[chapter - 1]
    seed = sum(index * ord(letter) for index, letter in enumerate(room_id, start=1))
    art = _ambient_plate(_ROOM_SIZE, colors, seed)
    paint(art, colors)
    return art if size == _ROOM_SIZE else pygame.transform.scale(art, size)


def passage_backdrop(chapter: int, size: tuple[int, int] = _ROOM_SIZE) -> pygame.Surface:
    """Share the current section's color and structure with a connecting passage."""
    colors = _AMBIENT[chapter - 1]
    art = _ambient_plate(size, colors, 113 * chapter)
    width, height = size
    for x in range(20, width, 54):
        pygame.draw.line(art, colors.hull, (x, 21), (x, height), 3)
        pygame.draw.line(art, _mix(colors.hull, colors.seam, 0.39), (x + 2, 21), (x + 2, height))
    return art
