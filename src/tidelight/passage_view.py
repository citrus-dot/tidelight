"""Draw continuous camera travel across original room plates and pressure passages."""

from __future__ import annotations

from collections.abc import Callable
from math import ceil, floor, hypot
from typing import TYPE_CHECKING

import pygame

from .passage_layout import passage_path

if TYPE_CHECKING:
    from .passage_layout import PassagePath
    from .viewmodel import LevelViewModel, PassageViewModel


Color = tuple[int, int, int]
Point = tuple[float, float]
Skin = tuple[Color, Color, Color]
PilotPainter = Callable[[pygame.Surface, int, int, int, bool, int], None]

BRASS: Color = (241, 181, 116)
LAMP: Color = (219, 225, 202)
FOAM: Color = (123, 206, 197)


def _blend(a: Color, b: Color, weight: float) -> Color:
    return tuple(round(start + (end - start) * weight) for start, end in zip(a, b, strict=True))


def _smooth(t: float) -> float:
    return t * t * (3 - 2 * t)


def _center(world: LevelViewModel) -> Point:
    p = world.player
    return p.x + p.w / 2, p.y + p.h / 2


class PassageView:
    """Cache one surveyed space for each frozen passage model."""

    def __init__(self, size: tuple[int, int]) -> None:
        self._size = size
        self._model: int | None = None
        self._path: PassagePath | None = None
        self._plate: pygame.Surface | None = None
        self._source: pygame.Surface | None = None
        self._target: pygame.Surface | None = None
        self._origin = (0, 0)
        self._skins: tuple[Skin, Skin] | None = None

    def ready(self, passage: PassageViewModel) -> bool:
        return self._model == passage.identity

    def prepare(
        self, passage: PassageViewModel, source: pygame.Surface, target: pygame.Surface,
        source_skin: Skin, target_skin: Skin, backdrop: pygame.Surface | None = None,
    ) -> None:
        path = passage_path(passage.link, _center(passage.source_world), _center(passage.target_world))
        self._model, self._path = passage.identity, path
        self._skins = source_skin, target_skin
        self._source, self._target = source, target
        sx, sy = path.source_origin
        tx, ty = path.target_origin
        width, height = self._size
        left, top = floor(min(sx, tx)), floor(min(sy, ty))
        right, bottom = ceil(max(sx, tx)) + width, ceil(max(sy, ty)) + height
        self._origin = left, top
        art = pygame.Surface((right - left, bottom - top))
        art.fill(_blend(source_skin[0], target_skin[0], 0.48))
        if backdrop is not None:
            for y in range(0, art.get_height(), backdrop.get_height()):
                for x in range(0, art.get_width(), backdrop.get_width()):
                    art.blit(backdrop, (x, y))

        start, end = (self._art_point(point) for point in (path.source_port, path.target_port))
        self._connector(art, start, end, passage.link.style, source_skin, target_skin)
        art.blit(source, (sx - left, sy - top))
        art.blit(target, (tx - left, ty - top))
        if passage.link.axis == "y":
            self._shaft_neck(art, self._art_point(path.points[0]), start, source_skin)
            self._shaft_neck(art, self._art_point(path.points[-1]), end, target_skin)
        self._hatch(art, start, passage.link.axis, passage.link.style, source_skin)
        self._hatch(art, end, passage.link.axis, passage.link.style, target_skin)
        self._plate = art

    def _art_point(self, point: Point) -> tuple[int, int]:
        return round(point[0] - self._origin[0]), round(point[1] - self._origin[1])

    @staticmethod
    def _connector(
        art: pygame.Surface, start: Point, end: Point, style: str, source: Skin, target: Skin,
    ) -> None:
        dx, dy = end[0] - start[0], end[1] - start[1]
        length = hypot(dx, dy)
        if not length:
            return
        dx, dy = dx / length, dy / length
        inset = 17 if style == "hidden" else 24 if style == "shaft" else 29
        depth = _blend(source[0], target[0], 0.56)
        shell = _blend(source[1], target[1], 0.52)
        edge = _blend(source[2], target[2], 0.52)

        def at(along: float, across: float) -> tuple[int, int]:
            return round(start[0] + dx * along - dy * across), round(start[1] + dy * along + dx * across)

        def band(half: int, color: Color) -> None:
            pygame.draw.polygon(art, color, (at(0, -half), at(length, -half), at(length, half), at(0, half)))

        band(inset + 7, _blend(depth, shell, 0.18))
        band(inset + 4, shell)
        band(inset, _blend(depth, shell, 0.40))
        band(inset - 5, _blend(depth, shell, 0.23))
        for side in (-1, 1):
            along = side * (inset - 3)
            pygame.draw.line(art, edge, at(0, along), at(length, along))
            shadow = side * (inset - 5)
            pygame.draw.line(art, shell, at(0, shadow), at(length, shadow), 2)
            offset = side * (inset + 3)
            pygame.draw.line(art, _blend(shell, depth, 0.46), at(0, offset), at(length, offset))

        step = 11 if style == "shaft" else 15 if style == "hidden" else 18
        for index, along in enumerate(range(10, round(length) - 4, step)):
            proportion = along / length
            tint = _blend(source[1], target[1], proportion)
            if style == "shaft":
                pygame.draw.line(art, tint, at(along, -inset + 1), at(along, inset - 1))
                pygame.draw.line(art, edge, at(along + 3, -8), at(along + 3, -4))
            else:
                for side in (-1, 1):
                    pygame.draw.lines(art, tint, False, (at(along - 1, side * (inset + 4)),
                                                        at(along + 1, side * (inset - 3)),
                                                        at(along + 5, side * (inset - 9))), 2)
                    pygame.draw.line(art, edge, at(along, side * (inset + 2)), at(along + 3, side * (inset + 2)))
            if index % 2 == 0:
                marker = -inset + 5 if style != "shaft" else inset - 4
                x, y = at(along + 2, marker)
                pygame.draw.circle(art, depth, (x, y), 3)
                art.set_at((x, y), BRASS if style != "shaft" else FOAM)
            if style == "airlock" and index % 3 == 1:
                x, y = at(along + 1, 4)
                pygame.draw.rect(art, _blend(depth, shell, 0.55), (x - 3, y - 7, 7, 14))
                pygame.draw.rect(art, edge, (x - 2, y - 5, 4, 3), 1)
            elif style == "baffle":
                for side in (-1, 1):
                    pygame.draw.line(art, edge, at(along, side * 17), at(along + 7, side * 9), 2)
                    pygame.draw.line(art, shell, at(along + 3, side * 17), at(along + 9, side * 10))

    @staticmethod
    def _shaft_neck(art: pygame.Surface, anchor: tuple[int, int], port: tuple[int, int], skin: Skin) -> None:
        x, y = anchor
        depth, shell, edge = skin
        end = port[1]
        entry = y + (7 if end > y else -7)
        top, bottom = min(entry, end), max(entry, end)
        if bottom <= top:
            return
        pygame.draw.rect(art, shell, (x - 11, top, 23, bottom - top + 1))
        pygame.draw.rect(art, _blend(depth, shell, 0.22), (x - 8, top, 17, bottom - top + 1))
        for side in (-1, 1):
            rail = x + 9 * side
            pygame.draw.line(art, edge, (rail, top), (rail, bottom))
        pygame.draw.line(art, edge, (x - 11, entry), (x + 11, entry))

    @staticmethod
    def _hatch(art: pygame.Surface, point: tuple[int, int], axis: str, style: str, skin: Skin) -> None:
        x, y = point
        depth, shell, edge = skin
        aperture = 13 if style == "hidden" else 16
        if axis == "x":
            pygame.draw.rect(art, depth, (x - 5, y - aperture, 11, aperture * 2 + 1))
            pygame.draw.line(art, shell, (x - 5, y - aperture), (x - 5, y + aperture), 2)
            for side in (-1, 1):
                rail = y + side * (aperture + 1)
                pygame.draw.line(art, edge, (x - 6, rail), (x + 6, rail), 2)
                art.set_at((x, rail), BRASS)
        else:
            pygame.draw.rect(art, depth, (x - aperture, y - 4, aperture * 2 + 1, 9))
            pygame.draw.line(art, shell, (x - aperture, y - 4), (x + aperture, y - 4), 2)
            for side in (-1, 1):
                rail = x + side * (aperture + 1)
                pygame.draw.line(art, edge, (rail, y - 6), (rail, y + 6), 2)
                art.set_at((rail, y), FOAM)

    @staticmethod
    def _travel(passage: PassageViewModel, progress: float) -> float:
        if passage.chapter_lines:
            if progress < 0.29:
                return 0.46 * _smooth(progress / 0.29)
            if progress < 0.68:
                return 0.46 + 0.08 * _smooth((progress - 0.29) / 0.39)
            return 0.54 + 0.46 * _smooth((progress - 0.68) / 0.32)
        return _smooth(progress)

    def _still(
        self, canvas: pygame.Surface, passage: PassageViewModel, show_target: bool, draw_pilot: PilotPainter,
    ) -> None:
        assert self._model == passage.identity and self._source is not None and self._target is not None
        world = passage.target_world if show_target else passage.source_world
        canvas.blit(self._target if show_target else self._source, (0, 0))
        player = world.player
        x, y = _center(world)
        draw_pilot(canvas, round(x), round(y + player.h / 2), player.facing, player.dash_ready, 0)

    def draw(self, canvas: pygame.Surface, passage: PassageViewModel, motion: bool, draw_pilot: PilotPainter) -> None:
        assert self._model == passage.identity and self._path is not None and self._plate is not None
        progress = max(0.0, min(1.0, passage.progress))
        if not motion or progress in (0.0, 1.0):
            self._still(canvas, passage, progress >= 0.50, draw_pilot)
            return

        width, height = self._size
        travel = self._travel(passage, progress)
        x, y = self._path.sample(travel)
        sx, sy = self._path.source_origin
        tx, ty = self._path.target_origin
        follow = 3.6 * travel * (1 - travel)
        camera_x = (sx + (tx - sx) * travel) * (1 - follow) + (x - width / 2) * follow
        camera_y = (sy + (ty - sy) * travel) * (1 - follow) + (y - height / 2) * follow
        camera_x = round(min(max(sx, tx), max(min(sx, tx), camera_x)))
        camera_y = round(min(max(sy, ty), max(min(sy, ty), camera_y)))
        left, top = self._origin
        canvas.blit(self._plate, (0, 0), pygame.Rect(camera_x - left, camera_y - top, width, height))
        self._shutters(canvas, passage, (camera_x, camera_y), travel)
        if travel < 0.09:
            self._blend_room(canvas, self._source, (sx - camera_x, sy - camera_y), 1 - travel / 0.09)
        elif travel > 0.91:
            self._blend_room(canvas, self._target, (tx - camera_x, ty - camera_y), (travel - 0.91) / 0.09)

        if 0.07 < travel < 0.93:
            self._wake(canvas, (camera_x, camera_y), travel, passage.link.style)
        pilot = passage.source_world.player if travel < 0.5 else passage.target_world.player
        if travel < 0.08 or travel > 0.9 or passage.link.axis == "y":
            facing = pilot.facing
        else:
            facing = passage.link.sign
        draw_pilot(canvas, round(x - camera_x), round(y - camera_y + pilot.h / 2), facing, pilot.dash_ready, 0)

    @staticmethod
    def _blend_room(canvas: pygame.Surface, room: pygame.Surface | None, at: Point, fraction: float) -> None:
        assert room is not None
        room.set_alpha(round(255 * fraction))
        canvas.blit(room, at)
        room.set_alpha(None)

    def _shutters(self, canvas: pygame.Surface, passage: PassageViewModel, camera: Point, travel: float) -> None:
        if passage.link.style != "airlock" or self._path is None or self._skins is None:
            return
        start, entry, exit_port, end = self._path.points
        along = 0 if passage.link.axis == "x" else 1
        length = abs(end[along] - start[along])
        if not length:
            return
        for point, skin in zip((entry, exit_port), self._skins, strict=True):
            crossing = abs(point[along] - start[along]) / length
            closed = round(12 * min(1.0, max(0.0, (abs(crossing - travel) - 0.025) / 0.09)))
            if not closed:
                continue
            x, y = round(point[0] - camera[0]), round(point[1] - camera[1])
            _, shell, edge = skin
            for side in (-1, 1):
                offset = -13 if side < 0 else 14 - closed
                rect = (x - 3, y + offset, 7, closed) if along == 0 else (x + offset, y - 3, closed, 7)
                pygame.draw.rect(canvas, shell, rect)
                pygame.draw.rect(canvas, edge, rect, 1)

    def _wake(self, canvas: pygame.Surface, camera: Point, travel: float, style: str) -> None:
        assert self._path is not None
        tones = ((45, 86, 88), (73, 120, 115), (123, 165, 144), LAMP)
        for index, tint in enumerate(tones):
            tail = max(0, travel - (len(tones) - index) * 0.008)
            x, y = self._path.sample(tail)
            px, py = round(x - camera[0]), round(y - camera[1] + (index % 2) - 2)
            if style == "hidden":
                pygame.draw.circle(canvas, tint, (px, py), 1, 1)
            else:
                pygame.draw.rect(canvas, tint, (px, py, 2 + index // 3, 1))
