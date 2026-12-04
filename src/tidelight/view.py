"""Original pixel art and the 320×180 game canvas."""

from __future__ import annotations

from math import sin, tau
from random import Random
from typing import TYPE_CHECKING

import pygame

from .world import MAX_ENERGY, TICK_HZ, TILE_SIZE

if TYPE_CHECKING:
    from .app import Game
    from .campaign import CampaignGame
    from .campaign_view import CampaignView
    from .world import World

WIDTH = 320
HEIGHT = 180
VOID = (3, 12, 22)
NAVY = (9, 27, 43)
WATER = (12, 46, 64)
STEEL = (39, 80, 91)
BLUE = (96, 151, 163)
FOAM = (225, 246, 231)
MINT = (123, 247, 199)
AMBER = (255, 169, 103)
HULL = (235, 208, 157)


def _time(ticks: int) -> str:
    seconds, remainder = divmod(ticks, TICK_HZ)
    minutes, seconds = divmod(seconds, 60)
    return f"{minutes:02}:{seconds:02}.{remainder * 100 // TICK_HZ:02}"


def _drone(
    surface: pygame.Surface,
    x: int,
    y: int,
    *,
    facing: int = 1,
    scale: int = 1,
    active: bool = True,
    pose: int = 0,
) -> None:
    # Build the hull in integer sprite units. The display sprite shares its silhouette.
    def block(color: tuple[int, int, int], bx: int, by: int, w: int, h: int) -> None:
        left = bx if facing > 0 else 14 - bx - w
        pygame.draw.rect(surface, color, (x + left * scale, y + by * scale, w * scale, h * scale))

    lamp = MINT if active else AMBER
    block(VOID, 2, 2 - pose, 11, 8 + pose)
    block(VOID, 3, 1 - pose, 9, 2)
    block(VOID, 3, 9, 9, 2)
    block(STEEL, 1, 4, 3, 5)
    block(AMBER, 0, 5, 2, 2)
    block(HULL, 4, 2 - pose, 7, 6 + pose)
    block(HULL, 3, 3 - pose, 9, 4 + pose)
    block(AMBER, 3, 7, 3, 2)
    block(WATER, 7, 3 - pose, 5, 4)
    block(lamp, 9, 4 - pose, 3, 2)
    block(FOAM, 10, 4 - pose, 1, 1)
    block(BLUE, 5, 9, 5, 1)
    block(BLUE, 8, 0 - pose, 1, 2)


class View:
    def __init__(self) -> None:
        if not pygame.font.get_init():
            pygame.font.init()
        self.canvas = pygame.Surface((WIDTH, HEIGHT))
        self.scene = pygame.Surface((WIDTH, HEIGHT))
        self._columns = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self._last_map: tuple[str, ...] = ()
        self._beacon = (0, 0)
        self._fade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self._fade.fill((2, 11, 20, 192))
        self._water = self._make_water()
        self._small = pygame.font.Font(None, 11)
        self._medium = pygame.font.Font(None, 16)
        self._headline = pygame.font.Font(None, 39)
        self._headline.set_bold(True)
        self._campaign_view: CampaignView | None = None

        random = Random(198)
        self._bubbles = [
            (random.randrange(WIDTH), random.randrange(20, HEIGHT), random.randrange(2, 6))
            for _ in range(23)
        ]

    def draw(self, game: Game | CampaignGame) -> pygame.Surface:
        if game.campaign is not None:
            if self._campaign_view is None:
                from .campaign_view import CampaignView

                self._campaign_view = CampaignView(self)
            return self._campaign_view.draw(game)
        if game.mode == "title":
            self._title(game.ticks)
        else:
            self._station(game)
            if game.mode == "win":
                self._win(game.world)
        return self.canvas

    def _text(
        self,
        text: str,
        x: int,
        y: int,
        color: tuple[int, int, int] = FOAM,
        font: pygame.font.Font | None = None,
    ) -> None:
        self.canvas.blit((font or self._small).render(text, False, color), (x, y))

    @staticmethod
    def _make_water() -> pygame.Surface:
        art = pygame.Surface((WIDTH, HEIGHT))
        for y in range(HEIGHT):
            depth = (HEIGHT - y) // 12
            pygame.draw.line(art, (6, 19 + depth, 33 + depth), (0, y), (WIDTH, y))

        # Soft light shafts and silhouettes place the deck inside a much larger station.
        pygame.draw.polygon(art, (10, 37, 52), ((160, 0), (188, 0), (119, 180), (65, 180)))
        pygame.draw.polygon(art, (10, 36, 51), ((232, 0), (246, 0), (213, 180), (177, 180)))
        pygame.draw.polygon(art, (8, 28, 44), ((0, 119), (51, 107), (129, 132), (202, 109), (265, 111), (320, 94), (320, 180), (0, 180)))
        pygame.draw.polygon(art, NAVY, ((0, 144), (29, 124), (64, 135), (155, 146), (216, 128), (267, 133), (320, 125), (320, 180), (0, 180)))
        for x, y, width in ((21, 89, 14), (60, 96, 10), (130, 113, 16), (185, 90, 11), (288, 81, 19)):
            pygame.draw.rect(art, (12, 39, 54), (x, y, width, HEIGHT - y))
            pygame.draw.line(art, (18, 48, 63), (x + 2, y), (x + 2, HEIGHT))
            for vent_y in range(y + 4, HEIGHT, 9):
                pygame.draw.line(art, (22, 56, 68), (x + 4, vent_y), (x + width - 3, vent_y))
        return art

    def _water_motion(self, target: pygame.Surface, ticks: int) -> None:
        for x, y, period in self._bubbles:
            rise = ticks // period
            target.set_at(((x + rise // 7) % WIDTH, (y - rise) % HEIGHT), (26, 65, 77))

    def _title(self, ticks: int) -> None:
        self.canvas.blit(self._water, (0, 0))
        accent = (27, 67, 79)
        pygame.draw.circle(self.canvas, accent, (246, 78), 55, 1)
        pygame.draw.circle(self.canvas, (18, 51, 67), (246, 78), 47, 2)
        pygame.draw.line(self.canvas, WATER, (246, 17), (246, 138))
        pygame.draw.line(self.canvas, WATER, (184, 78), (308, 78))
        pygame.draw.rect(self.canvas, STEEL, (239, 24, 15, 3))
        pygame.draw.rect(self.canvas, STEEL, (239, 130, 15, 3))

        self._water_motion(self.canvas, ticks)
        bob = round(2 * sin(ticks * tau / 160))
        pygame.draw.polygon(self.canvas, (30, 87, 95), ((248, 79 + bob), (300, 58), (300, 96)))
        pygame.draw.polygon(self.canvas, (44, 112, 111), ((250, 79 + bob), (291, 70), (291, 86)))
        _drone(self.canvas, 205, 53 + bob, scale=5)

        pygame.draw.line(self.canvas, STEEL, (20, 35), (170, 35))
        pygame.draw.rect(self.canvas, MINT, (20, 35, 24, 1))
        self._text("TideLight", 19, 46, font=self._headline)
        self._text("Bring the station beacon online.", 21, 84, BLUE)
        self._button("Enter", "Deploy", 20, 104)

        pygame.draw.rect(self.canvas, VOID, (0, 146, WIDTH, 34))
        pygame.draw.line(self.canvas, STEEL, (0, 146), (WIDTH, 146))
        for x, action, keys in (
            (20, "Move", "Arrows / WASD"),
            (102, "Jump", "Z / Space"),
            (167, "Dash", "X"),
            (221, "Grab wall", "C / Shift"),
        ):
            self._text(action, x, 153)
            self._text(keys, x, 165, BLUE)

    def _button(self, key: str, label: str, x: int, y: int) -> None:
        key_width = self._small.size(key)[0] + 10
        pygame.draw.rect(self.canvas, MINT, (x, y, key_width, 17))
        self._text(key, x + 5, y + 5, VOID)
        self._text(label, x + key_width + 6, y + 3, font=self._medium)

    def _build_map(self, world: World) -> None:
        self._columns.fill((0, 0, 0, 0))
        self._last_map = world.tiles
        for row, tiles in enumerate(world.tiles):
            for col, tile in enumerate(tiles):
                x, y = col * TILE_SIZE, row * TILE_SIZE
                if tile == "#":
                    self._metal_tile(world, col, row, x, y)
                elif tile == "^":
                    hinge = ((x, y + 7), (x + 4, y + 1), (x + 7, y + 7))
                    pygame.draw.polygon(self._columns, AMBER, hinge)
                    pygame.draw.line(self._columns, (156, 70, 55), hinge[0], hinge[-1])
                    self._columns.set_at((x + 4, y + 2), HULL)
                elif tile == "B":
                    self._beacon = x + 4, y + 4
                elif tile == "P":
                    pygame.draw.line(self._columns, STEEL, (x + 1, y + 7), (x + 6, y + 7))

    def _metal_tile(self, world: World, col: int, row: int, x: int, y: int) -> None:
        metal = (29, 63, 77) if (col + row) % 4 else (32, 69, 81)
        pygame.draw.rect(self._columns, metal, (x, y, TILE_SIZE, TILE_SIZE))
        if row == 0 or world.tiles[row - 1][col] != "#":
            pygame.draw.line(self._columns, BLUE, (x, y), (x + 7, y))
            pygame.draw.line(self._columns, STEEL, (x, y + 1), (x + 7, y + 1))
        if col == 0 or world.tiles[row][col - 1] != "#":
            pygame.draw.line(self._columns, BLUE, (x, y), (x, y + 7))
        if col + 1 == world.width or world.tiles[row][col + 1] != "#":
            pygame.draw.line(self._columns, STEEL, (x + 7, y + 1), (x + 7, y + 7))
        if (col + row * 2) % 3 == 0:
            pygame.draw.line(self._columns, WATER, (x + 2, y + 6), (x + 5, y + 6))
            self._columns.set_at((x + 6, y + 5), STEEL)

    def _station(self, game: Game) -> None:
        world = game.world
        player = world.player
        if world.tiles != self._last_map:
            self._build_map(world)
        self.scene.blit(self._water, (0, 0))
        self._water_motion(self.scene, game.ticks)
        self.scene.blit(self._columns, (0, 0))
        self._draw_beacon(game.ticks)
        for i, (x, y) in enumerate(world.trail, start=1):
            size = 1 if i < 3 else 2
            shade = STEEL if i < 3 else BLUE
            pygame.draw.rect(self.scene, shade, (round(x) + 2, round(y) + 3, size + 2, size))

        x, y = round(player.x + player.w / 2), round(player.y + player.h)
        knee = 1 if player.vy < -110 and player.state != "dash" else 0
        if player.state == "dash":
            dx, dy = world.shake_dir
            core = x - round(4 * dx), y - 6 - round(4 * dy)
            tip = x - round(10 * dx), y - 6 - round(10 * dy)
            pygame.draw.line(self.scene, MINT, core, tip, 2)
        _drone(self.scene, x - 7, y - 11, facing=player.facing, active=player.dash_ready, pose=knee)
        if world.flash_ticks > 0 and world.flash_ticks % 4 < 2:
            pygame.draw.rect(self.scene, FOAM, (x - 6, y - 11, 12, 11), 1)
        if game.debug:
            hitbox = round(player.x), round(player.y), player.w, player.h
            pygame.draw.rect(self.scene, AMBER, hitbox, 1)

        self.canvas.fill(VOID)
        dx, dy = world.shake_dir
        amount = min(2, (world.shake_ticks + 2) // 4)
        if world.shake_ticks % 2:
            amount = -amount
        self.canvas.blit(self.scene, (round(dx * amount), round(dy * amount)))
        self._hud(world)
        if game.debug:
            self._debug(world)
        elif game.mode == "play":
            self._instruction(player.x)

    def _draw_beacon(self, ticks: int) -> None:
        x, y = self._beacon
        radius = 8 + ticks // 8 % 5
        pygame.draw.circle(self.scene, (25, 78, 81), (x, y), radius, 1)
        pygame.draw.polygon(self.scene, WATER, ((x - 8, y + 3), (x - 6, y + 7), (x + 6, y + 7), (x + 8, y + 3)))
        pygame.draw.polygon(self.scene, MINT, ((x, y - 5), (x + 4, y), (x, y + 4), (x - 4, y)))
        pygame.draw.line(self.scene, FOAM, (x, y - 3), (x, y + 2))

    def _hud(self, world: World) -> None:
        player = world.player
        pygame.draw.rect(self.canvas, VOID, (0, 0, WIDTH, 17))
        pygame.draw.line(self.canvas, STEEL, (0, 16), (WIDTH, 16))
        self._text(_time(world.elapsed_ticks), 9, 5)
        self._text(f"Losses {world.deaths}", 59, 5, BLUE)

        diamond = ((137, 4), (141, 8), (137, 12), (133, 8))
        pygame.draw.polygon(self.canvas, MINT if player.dash_ready else BLUE, diamond, 0 if player.dash_ready else 1)
        self._text("Dash ready" if player.dash_ready else "Dash spent", 146, 5)
        self._text("Grip", 212, 5)
        pygame.draw.rect(self.canvas, WATER, (233, 6, 44, 5))
        width = max(0, min(44, round(44 * player.energy / MAX_ENERGY)))
        pygame.draw.rect(self.canvas, MINT if width > 9 else AMBER, (233, 6, width, 5))
        self._text("F1", 300, 5, BLUE)

    def _instruction(self, x: float) -> None:
        if x < 155:
            message = "Hold jump, then press X to cross"
        elif x < 224:
            message = "Jump again against a wall to push off"
        else:
            message = "Hold C and Up on the far wall"
        self._text(message, 9, 21, BLUE)
        self._text("R reset  /  Esc menu", 242, 21, BLUE)

    def _debug(self, world: World) -> None:
        player = world.player
        pygame.draw.rect(self.canvas, VOID, (6, 20, 158, 40))
        pygame.draw.rect(self.canvas, STEEL, (6, 20, 158, 40), 1)
        state = f"{player.state}  vx {player.vx:+.0f}  vy {player.vy:+.0f}"
        dash = f"Dash {world.dash_ticks}  Freeze {world.freeze_ticks}  Cooldown {world.dash_cooldown}"
        jump = f"Jump buffer {world.jump_buffer_ticks}  Edge grace {world.coyote_ticks}"
        self._text(state, 11, 24, MINT)
        self._text(dash, 11, 36)
        self._text(jump, 11, 48)

    def _win(self, world: World) -> None:
        self.canvas.blit(self._fade, (0, 0))
        pygame.draw.rect(self.canvas, NAVY, (49, 40, 222, 109))
        pygame.draw.rect(self.canvas, STEEL, (49, 40, 222, 109), 1)
        pygame.draw.rect(self.canvas, MINT, (49, 40, 29, 1))
        self._text("Beacon online", 63, 53, MINT, self._medium)
        self._text(_time(world.elapsed_ticks), 62, 70, font=self._headline)
        self._text(f"Losses {world.deaths}", 64, 105, BLUE)
        self._button("R", "Replay", 63, 121)
        self._button("Esc", "Menu", 165, 121)
