"""Window, input and scene flow for TideLight."""

import argparse
from collections import deque
from pathlib import Path

import pygame

from .audio import Audio
from .bindings import keymap
from .campaign import CampaignGame, SaveFile, default_save_path
from .view import HEIGHT, WIDTH, View
from .world import DIRECTION_AXES, TICK_HZ


KEY_ACTION = keymap({})


class Keyboard:
    """Translate physical keys to held actions and one-shot action presses."""

    def __init__(self, *, prefer_recent_direction: bool = False) -> None:
        self._keys: dict[int, str] = {}
        self._down: set[int] = set()
        self._pressed: dict[str, None] = {}
        self._prefer_recent_direction = prefer_recent_direction
        self._map = KEY_ACTION
        self._in_settings = False
        self._capture = False
        self._settings_keys: deque[int] = deque()
        self._captured_key: int | None = None

    def configure(self, game: CampaignGame) -> None:
        in_settings = game.mode == "settings"
        overrides = game.progress.bindings
        mapping = keymap(overrides) if overrides and game.mode not in {"select", "settings"} else KEY_ACTION
        if in_settings != self._in_settings or mapping != self._map:
            self._keys.clear()
            self._pressed.clear()
            self._settings_keys.clear()
            self._captured_key = None
        self._in_settings = in_settings
        self._capture = game.settings_capture
        self._map = mapping

    def handle(self, event: pygame.event.Event) -> None:
        if event.type == pygame.WINDOWFOCUSLOST:
            self._keys.clear()
            self._down.clear()
            self._pressed.clear()
            self._settings_keys.clear()
            self._captured_key = None
        elif event.type == pygame.KEYDOWN:
            key = event.key
            if getattr(event, "repeat", False) or key in self._down:
                return
            self._down.add(key)
            if self._in_settings:
                self._settings_keys.append(key)
                return
            action = self._map.get(key)
            if action is None:
                return
            if action not in self._keys.values():
                self._pressed[action] = None
            self._keys[key] = action
        elif event.type == pygame.KEYUP:
            self._down.discard(event.key)
            self._keys.pop(event.key, None)

    def snapshot(self) -> tuple[frozenset[str], frozenset[str]]:
        if self._in_settings:
            pressed = frozenset()
            # Keep Enter and the following physical key in order even within one frame.
            if self._settings_keys:
                key = self._settings_keys.popleft()
                if self._capture:
                    self._captured_key = key
                elif action := KEY_ACTION.get(key):
                    pressed = frozenset((action,))
            return frozenset(), pressed

        held = set(self._keys.values())
        if self._prefer_recent_direction:
            for negative, positive in DIRECTION_AXES:
                axis = {negative, positive}
                if axis <= held:
                    order = reversed(self._keys.values())
                elif axis.isdisjoint(held) and axis <= self._pressed.keys():
                    order = reversed(self._pressed)
                else:
                    continue
                recent = next(action for action in order if action in axis)
                older = negative if recent == positive else positive
                held.discard(older)
                self._pressed.pop(older, None)
        pressed = frozenset(self._pressed)
        self._pressed.clear()
        return frozenset(held), pressed

    def take_captured_key(self) -> int | None:
        key, self._captured_key = self._captured_key, None
        return key


class FixedStepClock:
    """Convert frame time to exact ticks, keeping the fractional remainder."""

    def __init__(self) -> None:
        self._remainder = 0

    def advance(self, elapsed_ms: int) -> int:
        # Units of one thousandth of a simulation step make 60 Hz exact.
        elapsed_units = min(elapsed_ms * TICK_HZ, 6_000)
        steps, self._remainder = divmod(self._remainder + elapsed_units, 1_000)
        return steps


def advance_input(game: CampaignGame, keyboard: Keyboard) -> None:
    keyboard.configure(game)
    held, pressed = keyboard.snapshot()
    if (key := keyboard.take_captured_key()) is not None:
        game.capture_binding(key)
    game.step(held, pressed)


def viewport(size: tuple[int, int]) -> pygame.Rect:
    width, height = size
    fit = min(width / WIDTH, height / HEIGHT)
    scale = max(1, int(fit)) if fit >= 1 else fit
    area = pygame.Rect(0, 0, max(1, int(WIDTH * scale)), max(1, int(HEIGHT * scale)))
    area.center = width // 2, height // 2
    return area


def main(*, save_path: Path | None = None) -> None:
    if save_path is None:
        parser = argparse.ArgumentParser(description="TideLight, an underwater precision platformer")
        parser.add_argument("--save-file", type=Path, help="read and write campaign progress at this path")
        save_path = parser.parse_args().save_file

    pygame.display.init()
    try:
        audio = Audio()
        desktop_width, desktop_height = pygame.display.get_desktop_sizes()[0]
        scale = max(1, min(4, desktop_width // WIDTH, (desktop_height - 56) // HEIGHT))
        pygame.display.set_mode((WIDTH * scale, HEIGHT * scale), pygame.RESIZABLE)
        pygame.display.set_caption("TideLight")

        game = CampaignGame(SaveFile(save_path or default_save_path()))
        view = View()
        keyboard = Keyboard(prefer_recent_direction=True)
        ticker = FixedStepClock()
        clock = pygame.time.Clock()
        scaled: pygame.Surface | None = None

        while True:
            elapsed_ms = clock.tick(60)
            keyboard.configure(game)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                keyboard.handle(event)
            for _ in range(ticker.advance(elapsed_ms)):
                advance_input(game, keyboard)
                audio.tick(game)

            canvas = view.draw(game)
            screen = pygame.display.get_surface()
            area = viewport(screen.get_size())
            if scaled is None or scaled.get_size() != area.size:
                scaled = pygame.Surface(area.size, depth=canvas)
            pygame.transform.scale(canvas, area.size, scaled)
            if area.size != screen.get_size():
                screen.fill((2, 8, 16))
            screen.blit(scaled, area)
            pygame.display.flip()
    except Exception:
        import traceback
        traceback.print_exc()
    finally:
        pygame.quit()
