"""Input, presentation and the packaged classroom route."""

import pygame

from tidelight.app import FixedStepClock, Game, Keyboard, load_world, viewport
from tidelight.view import View
from tidelight.world import MAX_ENERGY, TICK_HZ
from tools.demo import ASCEND, BOOST, REBOUND, ROUTE, held_frames, run_replay


def key(kind: int, code: int) -> pygame.event.Event:
    return pygame.event.Event(kind, key=code)


def test_press_survives_zero_step_and_only_reaches_the_first_catchup_step() -> None:
    clock = FixedStepClock()
    keyboard = Keyboard()
    keyboard.handle(key(pygame.KEYDOWN, pygame.K_z))
    assert clock.advance(8) == 0
    assert clock.advance(26) == 2
    assert keyboard.snapshot() == ({"jump"}, {"jump"})
    assert keyboard.snapshot() == ({"jump"}, set())


def test_keyboard_aliases_repeat_fast_taps_and_focus() -> None:
    keyboard = Keyboard()
    keyboard.handle(key(pygame.KEYDOWN, pygame.K_z))
    assert keyboard.snapshot() == ({"jump"}, {"jump"})
    keyboard.handle(key(pygame.KEYDOWN, pygame.K_z))
    keyboard.handle(key(pygame.KEYDOWN, pygame.K_SPACE))
    keyboard.handle(key(pygame.KEYUP, pygame.K_z))
    assert keyboard.snapshot() == ({"jump"}, set())
    keyboard.handle(pygame.event.Event(pygame.WINDOWFOCUSLOST))
    assert keyboard.snapshot() == (set(), set())
    keyboard.handle(key(pygame.KEYDOWN, pygame.K_x))
    keyboard.handle(key(pygame.KEYUP, pygame.K_x))
    assert keyboard.snapshot() == (set(), {"dash"})


def test_clock_limits_long_stalls() -> None:
    clock = FixedStepClock()
    assert clock.advance(15) == 0
    assert clock.advance(500) == 6
    assert clock.advance(2) == 1


def scheduled_route(render_hz: int) -> tuple[float, float, int, int]:
    game = Game(load_world())
    clock = FixedStepClock()
    frames = iter(held_frames(((1, "start"),) + ROUTE))
    previous = frozenset()
    for frame in range(1, render_hz * 5):
        frame_ms = frame * 1000 // render_hz - (frame - 1) * 1000 // render_hz
        for _ in range(clock.advance(frame_ms)):
            held = next(frames, frozenset())
            game.step(held, held - previous)
            previous = held
            if game.mode == "win":
                player = game.world.player
                return player.x, player.y, game.world.elapsed_ticks, game.world.deaths
    raise AssertionError("scheduled route did not reach the beacon")


def test_render_cadence_does_not_change_route_result() -> None:
    at_60 = scheduled_route(60)
    assert scheduled_route(30) == at_60 == scheduled_route(120)
    assert at_60[2:] == (254, 0)


def test_bundled_route_uses_all_three_challenges() -> None:
    game = Game(load_world())
    stages = (BOOST, REBOUND, ASCEND)
    current_stage = 0
    seen = set()
    milestones = [sum(ticks for ticks, _ in stage) for stage in stages]
    end = milestones[0]
    for tick, _ in enumerate(run_replay(game, ((1, "start"),) + ROUTE)):
        player = game.world.player
        if current_stage == 0 and player.state == "dash":
            seen.add("dash")
        if current_stage == 1 and player.state == "slide":
            seen.add("slide")
        if current_stage == 1 and player.vx < -130 and player.vy < 0:
            seen.add("wall-jump")
        if current_stage == 2 and player.state == "climb" and player.energy < MAX_ENERGY:
            seen.add("climb")
        if tick == end and current_stage < len(stages) - 1:
            current_stage += 1
            end += milestones[current_stage]

    assert seen == {"dash", "slide", "wall-jump", "climb"}
    assert game.mode == "win"
    assert game.world.deaths == 0
    game.step()
    assert game.world.elapsed_ticks == sum(milestones)


def test_title_debug_restart_win_replay_and_return_are_renderable() -> None:
    game = Game(load_world())
    view = View()
    title = view.draw(game).copy()
    assert title.get_size() == (320, 180)
    for _ in run_replay(game, ((1, "start"), (20, "right"), (1, "debug"))):
        pass
    assert game.mode == "play"
    assert game.debug
    spawn = load_world().player.x
    assert game.world.player.x > spawn
    for _ in run_replay(game, ((1, "restart"),) + ROUTE):
        pass
    assert game.mode == "win"
    assert game.world.elapsed_ticks > TICK_HZ
    win = view.draw(game)
    assert pygame.image.tobytes(title, "RGB") != pygame.image.tobytes(win, "RGB")
    game.step(pressed={"start"})
    assert game.mode == "play" and game.world.player.x == spawn
    assert game.world.elapsed_ticks == game.world.deaths == 0
    game.step(pressed={"back"})
    assert game.mode == "title"


def test_canvas_integer_scale_and_centering() -> None:
    assert viewport((1280, 720)) == pygame.Rect(0, 0, 1280, 720)
    assert viewport((1000, 700)) == pygame.Rect(20, 80, 960, 540)
