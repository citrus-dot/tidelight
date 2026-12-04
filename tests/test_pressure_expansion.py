"""Focused input and pickup checks for the expanded TideLight course."""

from collections.abc import Iterable
from math import hypot

import pytest

from tidelight.world import (
    ADVANCED_SPEEDS,
    ADVANCED_WINDOW_TICKS,
    CHARGE_LAUNCH_SPEED_X,
    CHARGE_LAUNCH_SPEED_Y,
    CHARGE_RIG_TICKS,
    COYOTE_TICKS,
    FeedbackCue,
    NEUTRAL_JUMP_SPEED_X,
    NEUTRAL_JUMP_SPEED_Y,
    SHORT_TAKEOFF_WINDOW_TICKS,
    World,
)


def room(*features: tuple[int, int, str], spawn: tuple[int, int] = (3, 15),
         floor: Iterable[int] = range(40)) -> World:
    rows = [["."] * 40 for _ in range(22)]
    for column in floor:
        rows[16][column] = "#"
    for x, y, tile in (*features, (*spawn, "P"), (38, 2, "B")):
        rows[y][x] = tile
    return World.from_text("\n".join(map("".join, rows)))


def begin_dash(world: World, *aim: str) -> None:
    world.step(held={*aim, "dash"}, pressed={"dash"})


def finish_dash(world: World) -> None:
    for _ in range(12):
        if not world.dash_ticks:
            return
        world.step()
    pytest.fail("Dash did not finish")


@pytest.mark.parametrize("delay", [ADVANCED_WINDOW_TICKS - 1, ADVANCED_WINDOW_TICKS])
def test_wave_late_input_has_an_eight_tick_window(delay: int) -> None:
    world = room(spawn=(3, 12))
    world.advanced_moves = True
    begin_dash(world, "right", "down")
    finish_dash(world)
    assert world.player.grounded
    for _ in range(delay):
        world.step()
    world.step(held={"jump"}, pressed={"jump"})
    assert world.events == (["wave_dash"] if delay < ADVANCED_WINDOW_TICKS else ["jump"])


@pytest.mark.parametrize("delay", [SHORT_TAKEOFF_WINDOW_TICKS - 1, SHORT_TAKEOFF_WINDOW_TICKS])
def test_wall_bounce_retains_its_original_six_tick_window(delay: int) -> None:
    wall = tuple((8, row, "#") for row in range(2, 16))
    world = room(*wall, spawn=(7, 12))
    world.advanced_moves = True
    begin_dash(world, "up")
    finish_dash(world)
    for _ in range(delay):
        world.step()
    world.step(held={"jump"}, pressed={"jump"})
    assert ("wall_bounce" in world.events) is (delay < SHORT_TAKEOFF_WINDOW_TICKS)


def test_ground_super_launches_higher_and_farther_than_hyper() -> None:
    metrics = {}
    for kind, aim, launch_ticks in (("super_dash", ("right",), 3), ("hyper_dash", ("right", "down"), 4)):
        world = room()
        world.advanced_moves = world.super_dashes = True
        floor_y = world.player.y
        begin_dash(world, *aim)
        world.step(held={"right", "jump"}, pressed={"jump"})
        for _ in range(launch_ticks - 2):
            world.step(held={"right", "jump"})
        assert kind in world.events
        assert kind in world.used_techniques
        speed_x, speed_y = ADVANCED_SPEEDS[kind]
        assert (world.player.vx, world.player.vy) == (speed_x, -speed_y)
        launch_x, highest = world.player.x, world.player.y
        for _ in range(50):
            world.step(held={"right", "jump"})
            highest = min(highest, world.player.y)
            if world.player.grounded:
                break
        assert world.player.grounded
        metrics[kind] = world.player.x - launch_x, floor_y - highest
    assert metrics["super_dash"][0] > metrics["hyper_dash"][0] + 10
    assert metrics["super_dash"][1] > metrics["hyper_dash"][1] + 10


@pytest.mark.parametrize(("spawn", "enabled"), [((3, 12), True), ((3, 15), False)])
def test_air_dash_and_unconfigured_rooms_do_not_produce_super(spawn: tuple[int, int], enabled: bool) -> None:
    world = room(spawn=spawn)
    world.advanced_moves = True
    world.super_dashes = enabled
    begin_dash(world, "right")
    world.step(held={"jump"}, pressed={"jump"})
    for _ in range(15):
        world.step(held={"jump"})
        assert "super_dash" not in world.events


def test_neutral_jump_peels_away_then_allows_a_return_without_grip_cost() -> None:
    wall = tuple((8, row, "#") for row in range(2, 16))
    world = room(*wall, spawn=(7, 12))
    world.neutral_jumps = True
    world.player.energy = 43
    start_y = world.player.y
    world.step(held={"jump"}, pressed={"jump"})
    assert world.events == ["neutral_jump"]
    assert world.used_techniques == {"neutral_jump"}
    assert (world.player.vx, world.player.vy) == (-NEUTRAL_JUMP_SPEED_X, -NEUTRAL_JUMP_SPEED_Y)
    for _ in range(20):
        world.step(held={"right", "jump"})
    assert world.player.wall == 1 and world.player.y < start_y - 20
    assert world.player.energy == 43


@pytest.mark.parametrize("key", ["left", "right", "grab"])
def test_held_direction_or_grab_keeps_the_regular_wall_jump(key: str) -> None:
    wall = tuple((8, row, "#") for row in range(2, 16))
    world = room(*wall, spawn=(7, 12))
    world.neutral_jumps = True
    world.player.x = 58
    world.step(held={"jump", key}, pressed={"jump"})
    assert world.events == ["wall_jump"]
    assert not world.used_techniques


@pytest.mark.parametrize("delay", [COYOTE_TICKS - 1, COYOTE_TICKS])
def test_coyote_event_records_only_a_jump_in_real_ledge_grace(delay: int) -> None:
    world = room(floor=range(7))
    world.advanced_moves = True
    for _ in range(60):
        world.step(held={"right"})
        if not world.player.grounded:
            break
    assert not world.player.grounded
    for _ in range(delay):
        world.step()
    world.step(held={"jump"}, pressed={"jump"})
    if delay < COYOTE_TICKS:
        assert world.events == ["jump", "coyote_jump"]
        assert world.used_techniques == {"coyote_jump"}
        assert world.feedback[0].kind == "coyote_jump"
    else:
        assert not world.events
        assert not world.used_techniques


def stand_on_rig(world: World) -> None:
    for _ in range(30):
        world.step(held={"right"})
        if world.near_charge:
            return
    pytest.fail("Diver did not reach the rig")


def test_charge_rig_locks_in_place_and_releases_without_spending_dash() -> None:
    world = room((5, 15, "Q"))
    stand_on_rig(world)
    start_x, start_y = world.player.x, world.player.y
    begin_dash(world, "right")
    assert world.charge_at == (5, 15) and world.charge_ticks == 1
    for _ in range(CHARGE_RIG_TICKS - 1):
        world.step(held={"left", "dash"})
        assert (world.player.x, world.player.y) == (start_x, start_y)
        assert not world.events
    assert world.charge_ticks == CHARGE_RIG_TICKS
    world.step()

    assert world.events == ["charge_launch"]
    assert world.used_techniques == {"charge_launch"}
    assert world.charge_at is None and not world.charge_ticks
    assert (world.player.vx, world.player.vy) == (-CHARGE_LAUNCH_SPEED_X, -CHARGE_LAUNCH_SPEED_Y)
    assert world.player.dash_ready
    speed = hypot(world.player.vx, world.player.vy)
    assert world.feedback == [FeedbackCue("charge_launch", 44, 124, world.player.vx / speed, world.player.vy / speed)]


def test_early_release_from_rig_falls_back_to_regular_dash() -> None:
    world = room((5, 15, "Q"))
    stand_on_rig(world)
    begin_dash(world, "right")
    world.step(held={"right"})
    assert world.events == ["dash"]
    assert world.charge_at is None and not world.charge_ticks
    assert not world.used_techniques


def test_jump_cancels_rig_charge_and_releases_the_diver_immediately() -> None:
    world = room((5, 15, "Q"))
    stand_on_rig(world)
    begin_dash(world, "right")
    world.step(held={"dash", "jump"}, pressed={"jump"})
    assert world.events == ["jump"]
    assert world.charge_at is None and not world.charge_ticks
    assert not world.player.grounded and world.player.dash_ready
    world.step()
    assert not world.events


def test_airborne_overlap_with_rig_still_starts_an_ordinary_dash() -> None:
    world = room((3, 11, "Q"), spawn=(3, 12))
    assert not world.near_charge
    begin_dash(world, "right")
    assert world.events == ["dash"]
    assert not world.charge_ticks


def test_room_pickups_are_separate_from_fragments_and_preserved_on_death() -> None:
    world = room((5, 15, "r"), (7, 15, "m"), (9, 15, "a"), (11, 15, "*"))
    observed = {}
    for _ in range(58):
        world.step(held={"right"})
        for cue in world.feedback:
            assert cue.kind in world.events
            observed[cue.kind] = cue
    assert observed == {
        "relic": FeedbackCue("relic", 44, 124),
        "memo": FeedbackCue("memo", 60, 124),
        "core": FeedbackCue("core", 76, 124),
        "fragment": FeedbackCue("fragment", 92, 124),
    }
    expected = {"relic": {(5, 15)}, "memo": {(7, 15)}, "core": {(9, 15)}}
    assert world.collected_pickups == world.pickup_positions == expected
    assert world.fragments == {(11, 15)}

    world.player.y = 176
    world.step()
    assert world.events == ["death"]
    assert world.collected_pickups == expected
    world.reset()
    assert not any(world.collected_pickups.values())
    assert world.pickup_positions == expected
