"""Original lantern-and-crew illustration for the completed TideLight archive."""

from __future__ import annotations

from math import cos, sin, tau
from random import Random

import pygame

from .tide_effects import BRASS, GOLD, PEARL, WATER


_STATIONS = ((199, 47), (219, 29), (242, 43), (258, 26), (281, 40), (294, 20))
_TELEMETRY = _STATIONS + ((284, 64), (268, 82), (250, 101))


class ArchiveArt:
    """A horizon, relay antenna and six lights drawn on the native pixel grid."""

    def __init__(self, size: tuple[int, int]) -> None:
        w, h = size
        self._plate = pygame.Surface(size)
        self._signal = pygame.Surface(size, pygame.SRCALPHA)
        plate = self._plate
        for y in range(h):
            depth = (y // 3 * 3) / h
            color = (round(14 - depth * 5), round(33 - depth * 12), round(46 - depth * 15))
            pygame.draw.line(plate, color, (0, y), (w - 1, y))

        random = Random(711)
        for _ in range(780):
            x, y = random.randrange(w), random.randrange(h)
            ink = (29, 52, 62) if x > 153 else (19, 39, 49)
            plate.set_at((x, y), ink)
        for index in range(5):
            y = 61 + index * 15
            points = [(x, y + round(sin(x / 38 + index * 0.38) * 4 + cos(x / 67) * 3)) for x in range(0, w, 5)]
            pygame.draw.lines(plate, (22, 43, 53), False, points)

        pygame.draw.polygon(plate, (23, 48, 55), ((0, 157), (43, 136), (89, 144), (129, 124),
                                                 (179, 133), (222, 119), (267, 127), (320, 107), (320, 180), (0, 180)))
        pygame.draw.polygon(plate, (13, 32, 40), ((0, 157), (54, 158), (105, 143), (138, 150),
                                                 (185, 140), (230, 151), (272, 132), (320, 138), (320, 180), (0, 180)))
        pygame.draw.polygon(plate, (8, 23, 32), ((0, 168), (45, 153), (93, 167), (146, 159),
                                                (191, 169), (237, 159), (274, 167), (320, 154), (320, 180), (0, 180)))

        for start, end in zip(_TELEMETRY, _TELEMETRY[1:]):
            pygame.draw.line(plate, (71, 89, 77), start, end)
        for radius in (51, 69):
            pygame.draw.arc(plate, (41, 65, 71), (245 - radius, 71 - radius, 2 * radius, 2 * radius), 0.35, 2.79)
        self._rig()

    def _rig(self) -> None:
        plate = self._plate
        hull = (24, 46, 51)
        rail = (61, 83, 81)
        shadow = (7, 20, 28)
        pygame.draw.polygon(plate, hull, ((198, 128), (209, 119), (240, 113), (265, 113),
                                         (274, 121), (299, 121), (301, 132), (285, 141), (209, 140)))
        pygame.draw.polygon(plate, shadow, ((198, 128), (242, 128), (269, 134), (299, 129),
                                           (301, 134), (283, 141), (211, 140)))
        pygame.draw.lines(plate, rail, False, ((203, 128), (215, 122), (241, 117), (266, 117), (278, 124), (298, 124)))
        pygame.draw.lines(plate, (81, 97, 87), False, ((222, 136), (231, 135), (250, 135), (277, 137)))
        pygame.draw.polygon(plate, hull, ((234, 113), (237, 105), (250, 101), (262, 106), (266, 114)))
        pygame.draw.line(plate, rail, (248, 106), (250, 99), 2)
        pygame.draw.line(plate, (129, 116, 88), (242, 107), (257, 107))
        pygame.draw.line(plate, rail, (212, 121), (216, 110))
        pygame.draw.line(plate, rail, (284, 121), (288, 109))
        pygame.draw.rect(plate, (37, 63, 66), (286, 108, 9, 2))
        for x in range(230, 269, 9):
            pygame.draw.line(plate, GOLD, (x, 123), (x + 3, 123))
        for x, y, width in ((207, 149, 25), (230, 153, 37), (249, 148, 36), (264, 160, 31)):
            pygame.draw.line(plate, (44, 62, 56), (x, y), (x + width, y))

    def draw(self, canvas: pygame.Surface, ticks: int, moving: bool) -> None:
        canvas.blit(self._plate, (0, 0))
        self._signal.fill((0, 0, 0, 0))
        phase = ticks * tau / 208 if moving else tau / 12
        for index, (x, y) in enumerate(_STATIONS):
            strength = round(24 + 20 * (1 + sin(phase - index * 0.61)))
            color = BRASS if index % 3 != 1 else WATER
            pygame.draw.circle(self._signal, (*color, strength), (x, y), 5)
            pygame.draw.line(self._signal, (*color, 212), (x - 2, y), (x + 2, y))
            pygame.draw.line(self._signal, (*color, 212), (x, y - 2), (x, y + 2))
            self._signal.set_at((x, y), (*PEARL, 255))
        beam_x = 290 + round(12 * sin(phase))
        pygame.draw.polygon(self._signal, (*BRASS, 35), ((250, 103), (beam_x, 68), (beam_x + 10, 89)))
        pygame.draw.circle(self._signal, (*BRASS, 83), (250, 103), 8)
        pygame.draw.circle(self._signal, (*BRASS, 225), (250, 103), 3)
        self._signal.set_at((250, 102), (*PEARL, 255))
        canvas.blit(self._signal, (0, 0))
