"""Check the demo replay or exercise it in a native window."""

import argparse
from collections.abc import Iterable, Iterator
from pathlib import Path
from time import monotonic
from unittest.mock import patch

import pygame

from tidelight import app
from tidelight.world import TICK_HZ


# Each block is a count of logic ticks and the keys held during those ticks.
# These inputs take the same path as live play all the way to the beacon.
BOOST = ((27, "right"), (7, "right jump"), (10, "right jump dash"), (26, "right"))
REBOUND = (
    (8, "right"),
    (13, "right jump"),
    (6, "right"),
    (12, "left jump"),
    (18, "jump"),
    (12, "right"),
    (17, "right jump"),
    (18, "jump"),
)
ASCEND = ((1, ""), (24, "right jump grab"), (36, "right up grab"), (19, "right"))
ROUTE = BOOST + REBOUND + ASCEND


def held_frames(blocks: Iterable[tuple[int, str]]) -> Iterator[frozenset[str]]:
    for ticks, keys in blocks:
        held = frozenset(keys.split())
        for _ in range(ticks):
            yield held


def run_replay(game: app.Game, blocks: Iterable[tuple[int, str]]) -> Iterator[frozenset[str]]:
    previous = frozenset()
    for held in held_frames(blocks):
        game.step(held, held - previous)
        previous = held
        yield held


def check_route() -> None:
    game = app.Game(app.load_world())
    for _ in run_replay(game, ((1, "start"),) + ROUTE):
        pass
    if game.mode != "win" or game.world.deaths:
        raise RuntimeError("The scripted route did not complete cleanly")
    ticks = game.world.elapsed_ticks
    print(f"Beacon lit in {ticks} ticks ({ticks / TICK_HZ:.2f}s), 0 failures")


def verify_window(seconds: int) -> None:
    """Send key events through the normal keyboard handler in the live app."""
    script = tuple(held_frames(
        ((60, ""), (1, "start"), (85, "right"), (10, ""), (1, "debug"),
         (20, ""), (1, "restart")) + ROUTE +
        ((100, ""), (1, "start"), (25, ""), (1, "back"), (90, ""))
    ))
    keyboard_class = app.Keyboard
    game_class = app.Game
    key_codes = {action: key for key, action in reversed(app.KEY_ACTION.items())}
    game: app.Game
    started: float | None = None
    finished = False
    observed = {"win": 0, "title": 0, "respawn": 0, "restart": 0, "replay": 0, "debug": 0}

    def create_game(world):
        nonlocal game
        game = game_class(world)
        return game

    class ScriptedKeyboard(keyboard_class):
        previous = frozenset()
        last_mode = "title"
        last_deaths = 0
        last_debug = False

        def snapshot(self):
            nonlocal started, finished
            if started is None:
                started = monotonic()
                print(f"Window {pygame.display.get_driver()} {pygame.display.get_window_size()}", flush=True)

            if game.mode != self.last_mode:
                if game.mode in {"win", "title"}:
                    observed[game.mode] += 1
                elif self.last_mode == "win":
                    observed["replay"] += 1
            if game.world.deaths > self.last_deaths:
                observed["respawn"] += 1
            if game.world.deaths < self.last_deaths and game.world.elapsed_ticks == 0:
                observed["restart"] += 1
            if game.debug != self.last_debug:
                observed["debug"] += 1
            self.last_mode = game.mode
            self.last_deaths = game.world.deaths
            self.last_debug = game.debug

            if not finished and monotonic() - started >= seconds:
                finished = True
                pygame.event.post(pygame.event.Event(pygame.QUIT))

            held = script[game.ticks % len(script)]
            for action in sorted(self.previous - held):
                self.handle(pygame.event.Event(pygame.KEYUP, key=key_codes[action]))
            for action in sorted(held - self.previous):
                self.handle(pygame.event.Event(pygame.KEYDOWN, key=key_codes[action]))
            self.previous = held
            return super().snapshot()

    with patch.object(app, "Game", create_game), patch.object(app, "Keyboard", ScriptedKeyboard):
        app.main(demo=True)

    if started is None or not finished or not all(observed.values()):
        raise RuntimeError(f"Window check incomplete: {observed}")
    print(f"Window check {monotonic() - started:.1f}s, {game.ticks} ticks, {observed}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="Verify the complete deterministic route")
    window = commands.add_parser("window", help="Replay through the actual Pygame window")
    window.add_argument("--seconds", type=int, default=300)
    args = parser.parse_args()
    if args.command == "check":
        check_route()
    elif args.seconds < 12:
        parser.error("the window check requires at least 12 seconds for a full cycle")
    else:
        verify_window(args.seconds)


if __name__ == "__main__":
    main()
