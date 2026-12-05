"""Player input at tick, hitstop and screen boundaries."""

import pygame
import pytest

from tidelight.app import Keyboard
from tidelight.campaign import CampaignGame, chart_step
from tidelight.world import COYOTE_TICKS, ECHO_TICKS, INTERACT_BUFFER_TICKS, World


def key(keyboard: Keyboard, kind: int, code: int) -> None:
    keyboard.handle(pygame.event.Event(kind, key=code))


def room(*features: tuple[int, int, str], floor_width: int = 40) -> World:
    rows = [["."] * 40 for _ in range(22)]
    rows[16][:floor_width] = ["#"] * floor_width
    rows[15][3] = "P"
    rows[2][38] = "B"
    for column, row, tile in features:
        rows[row][column] = tile
    return World.from_text("\n".join(map("".join, rows)))


def test_two_jump_aliases_before_a_tick_create_one_edge() -> None:
    keyboard = Keyboard(prefer_recent_direction=True)
    key(keyboard, pygame.KEYDOWN, pygame.K_z)
    key(keyboard, pygame.KEYDOWN, pygame.K_SPACE)
    assert keyboard.snapshot() == ({"jump"}, {"jump"})
    key(keyboard, pygame.KEYUP, pygame.K_z)
    assert keyboard.snapshot() == ({"jump"}, set())
    key(keyboard, pygame.KEYUP, pygame.K_SPACE)
    assert keyboard.snapshot() == (set(), set())


def test_latest_direction_wins_per_axis_and_release_restores_older_hold() -> None:
    keyboard = Keyboard(prefer_recent_direction=True)
    for code in (pygame.K_a, pygame.K_w, pygame.K_RIGHT, pygame.K_s):
        key(keyboard, pygame.KEYDOWN, code)
    assert keyboard.snapshot() == ({"right", "down"}, {"right", "down"})
    key(keyboard, pygame.KEYDOWN, pygame.K_a)  # An OS duplicate must not change intent.
    assert keyboard.snapshot() == ({"right", "down"}, set())
    key(keyboard, pygame.KEYUP, pygame.K_RIGHT)
    key(keyboard, pygame.KEYUP, pygame.K_s)
    assert keyboard.snapshot() == ({"left", "up"}, set())

    legacy = Keyboard()
    key(legacy, pygame.KEYDOWN, pygame.K_LEFT)
    key(legacy, pygame.KEYDOWN, pygame.K_RIGHT)
    assert legacy.snapshot() == ({"left", "right"}, {"left", "right"})


def test_tapped_aim_and_dash_survive_zero_tick_input_batch() -> None:
    keyboard = Keyboard(prefer_recent_direction=True)
    for code in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_x):
        key(keyboard, pygame.KEYDOWN, code)
        key(keyboard, pygame.KEYUP, code)
    held, pressed = keyboard.snapshot()
    assert not held and pressed == {"right", "up", "dash"}

    world = room()
    world.responsive_input = True
    world.step(held, pressed)
    assert world.events == ["dash"]
    assert world.player.vx > 0
    assert world.player.vy < 0
    assert world.player.vx == pytest.approx(-world.player.vy)


def test_tapped_dash_keeps_aim_when_waiting_for_cooldown() -> None:
    world = room()
    world.responsive_input = True
    world.step(held={"right"}, pressed={"dash"})
    for _ in range(60):
        world.step()
        if world.dash_cooldown == 3:
            break
    assert world.dash_cooldown == 3 and world.player.grounded
    world.step(pressed={"up", "dash"})
    assert not world.events
    world.step()
    world.step()
    assert world.events == ["dash"] and world.player.vx == 0
    assert world.player.vy < 0


def test_tapped_jump_still_works_on_last_tick_of_ledge_grace() -> None:
    world = room(floor_width=7)
    world.advanced_moves = False
    for _ in range(60):
        world.step(held={"right"})
        if not world.player.grounded:
            break
    assert not world.player.grounded
    for _ in range(COYOTE_TICKS - 1):
        world.step()
    keyboard = Keyboard(prefer_recent_direction=True)
    key(keyboard, pygame.KEYDOWN, pygame.K_z)
    key(keyboard, pygame.KEYUP, pygame.K_z)
    world.step(*keyboard.snapshot())
    assert world.events == ["jump"]
    assert world.player.vy < 0


def test_buffered_interaction_crosses_hitstop_and_activates_on_arrival() -> None:
    world = room((8, 15, "L"))
    world.player.x = 49.0
    assert not world.near_log

    world.step(held={"right"}, pressed={"dash", "interact"})
    assert world.events == ["dash"]
    assert world.interact_buffer_ticks == INTERACT_BUFFER_TICKS
    world.step()
    assert not world.events
    assert world.interact_buffer_ticks == INTERACT_BUFFER_TICKS
    world.step()
    assert world.near_log
    assert world.events == ["log"]
    world.step(held={"interact"})
    assert not world.events


def test_interact_on_first_travel_tick_honors_the_pre_move_in_range_target() -> None:
    world = room((6, 15, "L"))
    world.player.x = 62.5
    assert world.near_log
    world.step(held={"right"}, pressed={"dash"})
    world.step()
    world.step(pressed={"interact"})
    assert not world.near_log
    assert world.events == ["log"]


def test_interact_buffer_expires_without_retrigger_from_held_button() -> None:
    world = room((8, 15, "L"))
    world.step(held={"interact"}, pressed={"interact"})
    for _ in range(30):
        world.step(held={"right", "interact"})
        assert "log" not in world.events
    assert world.near_log and not world.interact_buffer_ticks


def test_echo_marker_animates_for_72_ticks_without_retrigger_on_hold() -> None:
    world = room((4, 15, "o"), (5, 15, "~"), (6, 15, "!"))
    for _ in range(60):
        world.step(held={"right"})
        if world.near_echo:
            break
    assert world.near_echo_at == (6, 15)
    world.step(held={"interact"}, pressed={"interact"})
    assert world.events == ["echo"]
    assert world.echo_at == (6, 15)
    assert world.echo_ticks == ECHO_TICKS
    for _ in range(ECHO_TICKS):
        world.step(held={"interact"})
        assert "echo" not in world.events
    assert world.echo_ticks == 0 and world.echo_at is None


@pytest.mark.parametrize("clearance", [False, True])
def test_optional_corner_forgiveness_only_nudges_into_clear_intended_space(clearance: bool) -> None:
    tiles = ((6, 12, "#"),) if clearance else ((6, 12, "#"), (7, 12, "#"))
    world = room(*tiles)
    legacy = room(*tiles)
    world.responsive_input = True
    legacy.responsive_input = False
    for trial in (world, legacy):
        trial.player.x = 55.0
        trial.step(held={"jump"}, pressed={"jump"})
        for _ in range(3):
            trial.step(held={"jump"})
        trial.step(held={"right", "jump"})

    assert legacy.player.y == 104
    assert legacy.player.vy == 0
    if clearance:
        assert world.player.x == pytest.approx(legacy.player.x + 1)
        assert world.player.y < 104
        assert world.player.vy < 0
    else:
        assert (world.player.x, world.player.y, world.player.vy) == (legacy.player.x, 104, 0)


def test_closing_briefing_carries_jump_to_first_play_tick_during_visual_arrival() -> None:
    game = CampaignGame()
    game.step(pressed={"start"})
    assert game.mode == "log"
    for _ in range(len(game.story) - 1):
        game.step(pressed={"start"})
    game.step(pressed={"start", "jump"})
    assert game.mode == "play" and game.world.elapsed_ticks == 0
    assert game.transition_kind == "room" and game.transition_ticks == game.transition_duration

    game.step()
    assert game.world.elapsed_ticks == 1 and game.world.events == ["jump"]
    assert game.transition_ticks > 0
    game.step()
    assert "jump" not in game.world.events


def test_chart_columns_clamp_and_cancel_returns_to_pause() -> None:
    assert chart_step(11, vertical=1) == 14
    assert chart_step(11, horizontal=1) == 8
    assert chart_step(14, horizontal=1) == 12
    assert chart_step(14, vertical=-1) == 10
    assert chart_step(14, vertical=1) == 17
    assert chart_step(18, vertical=-1) == 14
    assert chart_step(18, horizontal=1) == 15
    assert chart_step(18, vertical=1) == 21
    assert chart_step(27, vertical=1) == 1

    game = CampaignGame()
    game.step(pressed={"start"})
    game.step(pressed={"back"})  # Briefing closes to live play.
    game.step(pressed={"back"})
    assert game.mode == "pause"
    game.step(pressed={"select"})
    game.step(pressed={"back"})
    assert game.mode == "pause"
    assert game.transition_kind == "menu"
    game.step(pressed={"start", "dash", "up"})
    assert game.mode == "play" and game.transition_kind == "resume"
    game.step()
    assert game.world.events == ["dash"] and game.world.player.vy < 0
