"""Advanced takeoffs and position-bearing World effects."""

from collections.abc import Iterable
from dataclasses import FrozenInstanceError
from math import hypot

import pytest

from tidelight.world import (
    ADVANCED_LOCK_TICKS,
    ADVANCED_SPEEDS,
    ADVANCED_WINDOW_TICKS,
    DASH_COOLDOWN_TICKS,
    FeedbackCue,
    World,
)


TECHNIQUES = set(ADVANCED_SPEEDS)


def room(*features: tuple[int, int, str], spawn: tuple[int, int] = (3, 15),
         beacon: tuple[int, int] = (38, 2), floor: Iterable[int] = range(40), advanced: bool = True) -> World:
    rows = [["."] * 40 for _ in range(22)]
    for column in floor:
        rows[16][column] = "#"
    for x, y, tile in (*features, (*spawn, "P"), (*beacon, "B")):
        rows[y][x] = tile
    world = World.from_text("\n".join(map("".join, rows)))
    world.advanced_moves = advanced
    return world


def settle_dash(world: World, aim: set[str]) -> None:
    world.step(held=aim, pressed={"dash"})
    for _ in range(10):
        world.step()
        if not world.dash_ticks:
            return
    pytest.fail("Dash did not settle")


def buffer_jump(world: World, aim: set[str], event: str) -> int:
    world.step(held=aim, pressed={"dash"})
    world.step(held={"jump"}, pressed={"jump"})
    assert world.freeze_ticks == 1
    assert not world.events
    for tick in range(3, 12):
        world.step(held={"jump"})
        if event in world.events:
            return tick
    pytest.fail(f"No {event} after buffering Jump during dash hitstop")


def test_grounded_down_forward_dash_buffers_hyper_jump_through_hitstop() -> None:
    world = room()
    assert world.player.grounded
    assert buffer_jump(world, {"right", "down"}, "hyper_dash") == 4
    speed_x, speed_y = ADVANCED_SPEEDS["hyper_dash"]
    assert (world.player.vx, world.player.vy) == (speed_x, -speed_y)
    assert not world.player.grounded
    assert world.dash_cooldown > 0
    launch_cue, = world.feedback
    assert launch_cue.kind == "hyper_dash"
    assert launch_cue.x < world.player.x + world.player.w / 2
    assert hypot(launch_cue.dx, launch_cue.dy) == pytest.approx(1)

    for _ in range(ADVANCED_LOCK_TICKS):
        world.step(held={"left", "jump"})
        assert world.player.vx == speed_x
        assert not world.feedback
    world.step(held={"left", "jump"})
    assert world.player.vx < speed_x


@pytest.mark.parametrize("extra_delay", [0, 1])
def test_takeoff_window_expires_after_six_active_ticks(extra_delay: int) -> None:
    world = room()
    settle_dash(world, {"right", "down"})
    assert world.player.grounded
    for _ in range(ADVANCED_WINDOW_TICKS - 1 + extra_delay):
        world.step()
    world.step(held={"jump"}, pressed={"jump"})
    assert world.events == (["hyper_dash"] if not extra_delay else ["jump"])


def test_wave_dash_restores_charge_after_a_real_landing_even_with_early_input() -> None:
    world = room(spawn=(3, 12))
    assert not world.player.grounded
    # This is late enough for the normal jump buffer to expire before takeoff.
    assert buffer_jump(world, {"right", "down"}, "wave_dash") == 10
    speed_x, speed_y = ADVANCED_SPEEDS["wave_dash"]
    assert (world.player.vx, world.player.vy) == (speed_x, -speed_y)
    assert not world.player.grounded
    assert world.player.dash_ready and world.dash_cooldown == 0

    world.step(held={"right"}, pressed={"dash"})
    assert world.events == ["dash"]
    assert not world.player.dash_ready


@pytest.mark.parametrize("obstacle", ["jet", "wall", "gap"])
def test_wave_dash_requires_floor_not_a_jet_wall_or_open_drop(obstacle: str) -> None:
    floor = range(40)
    features: tuple[tuple[int, int, str], ...] = ()
    if obstacle == "jet":
        features = ((6, 15, "J"),)
    elif obstacle == "wall":
        features = tuple((5, row, "#") for row in range(9, 16))
    else:
        floor = range(0)
    world = room(*features, spawn=(3, 12), floor=floor)
    world.step(held={"right", "down"}, pressed={"dash"})
    world.step(held={"jump"}, pressed={"jump"})
    events: set[str] = set()
    for _ in range(11):
        world.step(held={"jump"})
        events.update(world.events)
    assert not (events & TECHNIQUES)
    if obstacle == "jet":
        assert "jet" in events


def test_vertical_dash_wall_bounce_launches_high_and_away() -> None:
    wall = tuple((8, row, "#") for row in range(4, 16))
    world = room(*wall, spawn=(7, 12))
    assert not world.player.wall  # The gap is within bounce reach but past ordinary wall contact.
    assert buffer_jump(world, {"up"}, "wall_bounce") == 3
    speed_x, speed_y = ADVANCED_SPEEDS["wall_bounce"]
    assert (world.player.vx, world.player.vy) == (-speed_x, -speed_y)
    assert world.dash_cooldown == DASH_COOLDOWN_TICKS
    assert not world.player.dash_ready
    assert world.feedback[0].dx < 0 and world.feedback[0].dy < 0


@pytest.mark.parametrize("aim", [{"right"}, {"left", "up"}, {"down"}])
def test_ordinary_dash_directions_do_not_unlock_takeoffs(aim: set[str]) -> None:
    wall = tuple((8, row, "#") for row in range(4, 16))
    world = room(*wall, spawn=(7, 12))
    world.step(held=aim, pressed={"dash"})
    world.step(held={"jump"}, pressed={"jump"})
    for _ in range(15):
        world.step(held={"jump"})
        assert not (set(world.events) & TECHNIQUES)


def test_legacy_world_can_dash_and_jump_without_triggering_advanced_motion() -> None:
    world = room(advanced=False)
    settle_dash(world, {"right", "down"})
    world.step(held={"jump"}, pressed={"jump"})
    assert world.events == ["jump"]
    assert not world.feedback


def test_each_tile_of_a_multibreak_has_its_own_directional_feedback() -> None:
    world = room((6, 14, "%"), (6, 15, "%"))
    for _ in range(40):
        world.step(held={"right"})
    world.step(held={"right"}, pressed={"dash"})
    world.step()
    world.step()
    assert world.events.count("break") == 2
    assert world.feedback == [FeedbackCue("break", 52, 116, 1, 0), FeedbackCue("break", 52, 124, 1, 0)]
    with pytest.raises(FrozenInstanceError):
        world.feedback[0].x = -1
    world.step()
    assert "break" not in world.events and not world.feedback


def test_pickups_portal_and_exit_keep_exact_tile_centres_in_feedback() -> None:
    world = room((5, 15, "*"), (7, 15, "E"), (9, 15, "?"), beacon=(13, 15))
    observed = {}
    for _ in range(130):
        world.step(held={"right"}, pressed={"interact"} if world.near_secret and "secret" not in observed else ())
        for cue in world.feedback:
            assert cue.kind in world.events
            observed[cue.kind] = cue
        if world.won:
            break
    assert observed == {
        "fragment": FeedbackCue("fragment", 44, 124),
        "recharge": FeedbackCue("recharge", 60, 124),
        "secret": FeedbackCue("secret", 76, 124),
        "win": FeedbackCue("win", 108, 124),
    }
    assert world.won
    world.step()
    assert not world.feedback


def test_break_and_beacon_feedback_are_both_preserved_on_the_winning_tick() -> None:
    world = room((6, 14, "%"), beacon=(6, 15))
    for _ in range(40):
        world.step(held={"right"})
    assert not world.won
    world.step(held={"right"}, pressed={"dash"})
    world.step()
    world.step()

    assert world.won
    assert world.events == ["break", "win"]
    assert world.feedback == [FeedbackCue("break", 52, 116, 1, 0), FeedbackCue("win", 52, 124)]


def test_required_takeoffs_gate_the_exit_and_locked_feedback_is_per_contact() -> None:
    world = room(beacon=(13, 15))
    world.required_techniques = frozenset(("hyper_dash",))
    spawn = world.player.x
    for _ in range(2):
        world.player.x = 105
        world.step()
        assert world.events == ["beacon_locked"]
        assert not world.won
        world.step()
        assert not world.events
        world.player.x = spawn
        world.step()

    buffer_jump(world, {"right", "down"}, "hyper_dash")
    assert world.used_techniques == {"hyper_dash"}
    for _ in range(70):
        world.step(held={"right", "jump"})
        if world.won:
            break
    assert world.won
    assert world.feedback[-1] == FeedbackCue("win", 108, 124)
    world.reset()
    assert not world.used_techniques
    assert world.required_techniques == {"hyper_dash"}


def test_winning_on_a_dash_landing_stops_the_queued_wave_takeoff() -> None:
    world = room(spawn=(3, 12), beacon=(7, 15))
    world.player.x += 1
    world.step(held={"right", "down"}, pressed={"dash"})
    world.step(held={"jump"}, pressed={"jump"})
    for _ in range(10):
        world.step(held={"jump"})
        if world.won:
            break
    assert world.won and world.player.grounded
    assert world.events == ["land", "recharge", "win"]
    assert world.feedback == [FeedbackCue("win", 60, 124)]
    world.step(held={"jump"}, pressed={"jump"})
    assert not world.events and not world.used_techniques


def test_death_clears_attempt_technique_history_and_pending_launches() -> None:
    world = room()
    required = frozenset(("hyper_dash", "wave_dash", "wall_bounce"))
    world.required_techniques = required
    buffer_jump(world, {"right", "down"}, "hyper_dash")
    assert world.used_techniques == {"hyper_dash"}

    world.player.y = 176
    world.player.vy = 0
    world.step(pressed={"jump"})
    assert world.events == ["death"]
    assert not world.used_techniques
    assert world.required_techniques == required
    world.step(held={"right"})
    assert not (set(world.events) & TECHNIQUES)
    assert world.player.vx < ADVANCED_SPEEDS["hyper_dash"][0]
