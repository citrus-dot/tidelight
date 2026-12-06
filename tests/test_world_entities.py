"""Regression coverage for original TideLight campaign room features."""

from collections.abc import Callable, Collection

import pytest

from tidelight.world import (
    CURRENT_RISE_SPEED,
    DASH_COOLDOWN_TICKS,
    INTERACT_REACH,
    JET_LAUNCH_SPEED,
    MAX_ENERGY,
    RELAY_REGEN_TICKS,
    TILE_SIZE,
    World,
)


def room(*features: tuple[int, int, str], spawn: tuple[int, int] = (3, 15),
         beacon: tuple[int, int] = (38, 2)) -> World:
    rows = [["."] * 40 for _ in range(22)]
    rows[16] = ["#"] * 40
    for column, row, symbol in (*features, (*spawn, "P"), (*beacon, "B")):
        rows[row][column] = symbol
    return World.from_text("\n".join(map("".join, rows)))


def advance_until(world: World, reached: Callable[[World], bool], held: Collection[str] = (),
                  *, limit: int = 240) -> None:
    if reached(world):
        return
    for _ in range(limit):
        world.step(held=held)
        if reached(world):
            return
    pytest.fail(f"Room condition did not occur within {limit} ticks")


def test_current_catches_a_fall_and_carries_the_diver_upward() -> None:
    world = room(*((3, row, "U") for row in range(10, 16)), spawn=(3, 5))
    advance_until(world, lambda state: state.in_current)
    entry_y = world.player.y
    assert world.player.vy > 0
    advance_until(world, lambda state: not state.in_current)
    assert world.player.y < entry_y
    assert world.player.vy < 0
    assert not world.player.grounded


def test_deep_current_caps_upward_drift() -> None:
    world = room(*((3, row, "U") for row in range(4, 16)), spawn=(3, 14))
    advance_until(world, lambda state: state.player.vy == -CURRENT_RISE_SPEED)
    for _ in range(20):
        world.step()
        assert world.in_current
        assert world.player.vy == -CURRENT_RISE_SPEED


def test_current_requires_overlap_at_a_tile_edge() -> None:
    world = room((0, 10, "U"))
    player = world.player
    player.x = 0
    player.y = 10 * TILE_SIZE - player.h
    assert not world.in_current
    player.y += 0.25
    assert world.in_current

    player.x = TILE_SIZE
    assert not world.in_current
    player.x -= 0.25
    assert world.in_current


def test_pressure_jet_launches_from_above_and_rearms_after_the_bounce() -> None:
    world = room((3, 15, "J"), spawn=(3, 8))
    advance_until(world, lambda state: "jet" in state.events)
    contact_y = world.player.y
    assert world.player.vy == -JET_LAUNCH_SPEED
    world.step()
    assert world.player.y < contact_y
    assert "jet" not in world.events
    advance_until(world, lambda state: "jet" in state.events)
    assert world.player.y == contact_y
    assert world.player.vy == -JET_LAUNCH_SPEED


def test_pressure_jet_breaks_a_down_dash_and_preserves_the_launch_velocity() -> None:
    world = room((3, 15, "J"), spawn=(3, 11))
    world.step(held=("down",), pressed=("dash",))
    advance_until(world, lambda state: "jet" in state.events)
    assert not world.dash_ticks
    assert world.player.vy == -JET_LAUNCH_SPEED
    assert world.dash_cooldown == DASH_COOLDOWN_TICKS


def test_relay_collected_in_mid_dash_makes_another_air_dash_available() -> None:
    world = room((6, 8, "E"), spawn=(3, 8))
    world.step(held=("right",), pressed=("dash",))
    advance_until(world, lambda state: "recharge" in state.events)
    assert world.dash_ticks
    assert not world.relay_ready(6, 8)
    assert world.player.energy == MAX_ENERGY
    advance_until(world, lambda state: not state.dash_ticks)
    assert not world.player.grounded
    assert world.player.dash_ready
    assert world.dash_cooldown == 0

    world.step(held=("up",), pressed=("dash",))
    assert world.events == ["dash"]
    assert not world.player.dash_ready


def test_relay_returns_after_two_seconds_and_requires_reentry() -> None:
    world = room((5, 15, "E"))
    advance_until(world, lambda state: "recharge" in state.events, ("right",))
    spent_at = world.elapsed_ticks
    assert not world.relay_ready(5, 15)
    for _ in range(RELAY_REGEN_TICKS - 1):
        world.step()
        assert "recharge" not in world.events
    assert not world.relay_ready(5, 15)
    world.step()
    assert world.elapsed_ticks == spent_at + RELAY_REGEN_TICKS
    assert world.relay_ready(5, 15)
    assert "recharge" not in world.events

    advance_until(world, lambda state: state.player.x + state.player.w <= 5 * TILE_SIZE, ("left",))
    advance_until(world, lambda state: "recharge" in state.events, ("right",))
    assert not world.relay_ready(5, 15)
    world.reset()
    assert world.relay_ready(5, 15)
    assert not world.relay_ready(4, 15)


def test_dash_pierces_a_fracture_but_cannot_break_through_a_solid_wall() -> None:
    world = room((1, 15, "^"), (6, 14, "%"), (6, 15, "%"), (7, 14, "#"),
                 (7, 15, "#"), (8, 14, "%"), (8, 15, "%"))
    for _ in range(40):
        world.step(held=("right",))
    assert world.player.x + world.player.w == 6 * TILE_SIZE
    assert not world.broken

    world.step(held=("right",), pressed=("dash",))
    advance_until(world, lambda state: "break" in state.events)
    assert world.events.count("break") == 2
    assert world.broken == {(6, 14), (6, 15)}
    advance_until(world, lambda state: not state.dash_ticks)
    assert world.player.x + world.player.w == 7 * TILE_SIZE
    assert world.broken == {(6, 14), (6, 15)}

    advance_until(world, lambda state: "death" in state.events, ("left",))
    assert not world.broken
    assert world.deaths == 1


def test_fragment_is_kept_on_death_and_cleared_on_full_restart() -> None:
    world = room((5, 15, "*"), (12, 15, "^"))
    advance_until(world, lambda state: "fragment" in state.events, ("right",))
    assert world.fragments == {(5, 15)}
    advance_until(world, lambda state: "death" in state.events, ("right",))
    assert world.fragments == {(5, 15)}
    for _ in range(40):
        world.step(held=("right",))
        assert "fragment" not in world.events
    world.reset()
    assert not world.fragments
    advance_until(world, lambda state: "fragment" in state.events, ("right",))


def test_interaction_requires_an_edge_and_selects_the_nearest_marker() -> None:
    world = room((7, 15, "L"), (8, 15, "L"), (13, 15, "?"))
    world.step(pressed=("interact",))
    assert not world.events
    advance_until(world, lambda state: state.near_log, ("right",))
    assert world.near_log_at == (7, 15)
    assert world.player.x + world.player.w >= 7 * TILE_SIZE - INTERACT_REACH
    world.step(held=("interact",))
    assert not world.events
    world.step(pressed=("interact",))
    assert world.events == ["log"]
    world.step()
    assert not world.events
    advance_until(world, lambda state: state.near_secret, ("right",))
    assert world.near_secret_at == (13, 15)
    world.step(pressed=("interact",))
    assert world.events == ["secret"]


def test_assist_rearms_air_dash_after_cooldown_and_preserves_grip() -> None:
    wall = [(8, row, "#") for row in range(16)]
    world = room(*wall, spawn=(7, 8))
    world.assist = True
    world.step(held=("left",), pressed=("dash",))
    advance_until(world, lambda state: not state.dash_ticks)
    assert not world.player.dash_ready
    advance_until(world, lambda state: state.player.dash_ready)
    assert not world.player.grounded
    world.step(held=("right",), pressed=("dash",))
    assert world.events == ["dash"]

    world.reset()
    assert world.assist
    world.step(held=("right",))
    for _ in range(50):
        world.step(held=("up", "grab"))
        assert world.player.energy == MAX_ENERGY
    assert world.player.state == "climb"


def test_beacon_emits_one_win_event_and_locks_the_timer() -> None:
    world = room(beacon=(6, 15))
    advance_until(world, lambda state: "win" in state.events, ("right",))
    won_at = world.elapsed_ticks
    world.step(held=("right",))
    assert world.won
    assert world.elapsed_ticks == won_at
    assert not world.events
