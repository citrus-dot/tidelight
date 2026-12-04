"""Headless regression tests for the TideLight room simulation."""

from collections.abc import Callable, Iterable
from math import hypot

import pytest

from tidelight.world import (
    COYOTE_TICKS,
    DASH_COOLDOWN_TICKS,
    DASH_SPEED,
    INPUT_BUFFER_TICKS,
    MAX_ENERGY,
    TICK_HZ,
    WALL_SLIDE_SPEED,
    World,
)


def room_text(
    *,
    spawn: tuple[int, int] = (3, 15),
    beacon: tuple[int, int] = (38, 2),
    floor: Iterable[int] = range(40),
    features: Iterable[tuple[int, int, str]] = (),
) -> str:
    rows = [["."] * 40 for _ in range(22)]
    for column in floor:
        rows[16][column] = "#"
    for column, row, tile in features:
        rows[row][column] = tile
    rows[spawn[1]][spawn[0]] = "P"
    rows[beacon[1]][beacon[0]] = "B"
    return "\n".join("".join(row) for row in rows)


def advance_until(
    world: World,
    condition: Callable[[World], bool],
    held: tuple[str, ...] = (),
    *,
    limit: int = 180,
) -> int:
    if condition(world):
        return 0
    for ticks in range(1, limit + 1):
        world.step(held=held)
        if condition(world):
            return ticks
    pytest.fail(f"room condition was not met after {limit} ticks")


def position(world: World) -> tuple[float, float]:
    return world.player.x, world.player.y


@pytest.mark.parametrize(
    ("row", "replacement"),
    [
        pytest.param(21, None, id="missing-row"),
        pytest.param(0, "." * 39, id="short-row"),
        pytest.param(0, "@" + "." * 39, id="unknown-tile"),
        pytest.param(15, "." * 40, id="missing-spawn"),
        pytest.param(2, "." * 40, id="missing-beacon"),
        pytest.param(3, "P" + "." * 39, id="duplicate-spawn"),
    ],
)
def test_room_rejects_malformed_text(row: int, replacement: str | None) -> None:
    rows = room_text().splitlines()
    if replacement is None:
        rows.pop(row)
    else:
        rows[row] = replacement

    with pytest.raises(ValueError):
        World.from_text("\n".join(rows))


def test_holding_jump_reaches_a_higher_apex_than_tapping() -> None:
    tapped = World.from_text(room_text())
    held = World.from_text(room_text())
    start_y = tapped.player.y
    tapped.step(held=("jump",), pressed=("jump",))
    held.step(held=("jump",), pressed=("jump",))

    advance_until(tapped, lambda world: world.player.vy >= 0)
    advance_until(held, lambda world: world.player.vy >= 0, ("jump",))

    assert held.player.y < tapped.player.y < start_y


@pytest.mark.parametrize(
    ("delay", "jumps"),
    [(COYOTE_TICKS - 1, True), (COYOTE_TICKS, False)],
)
def test_coyote_time_allows_jump_until_its_last_tick(delay: int, jumps: bool) -> None:
    world = World.from_text(room_text(floor=range(8)))
    advance_until(world, lambda room: not room.player.grounded, ("right",))
    for _ in range(delay):
        world.step(held=("right",))

    world.step(held=("right", "jump"), pressed=("jump",))

    assert (world.player.vy < 0) == jumps


def test_buffered_jump_fires_once_on_landing_and_expires_if_pressed_early() -> None:
    text = room_text(spawn=(3, 8))
    baseline = World.from_text(text)
    landing_tick = advance_until(baseline, lambda world: world.player.grounded)

    buffered = World.from_text(text)
    for _ in range(landing_tick - 2):
        buffered.step()
    buffered.step(held=("jump",), pressed=("jump",))
    assert not buffered.player.grounded
    buffered.step(held=("jump",))
    assert buffered.player.grounded
    buffered.step(held=("jump",))
    assert buffered.player.vy < 0
    advance_until(buffered, lambda world: world.player.grounded, ("jump",))
    buffered.step(held=("jump",))
    assert buffered.player.grounded

    expired = World.from_text(text)
    for _ in range(landing_tick - INPUT_BUFFER_TICKS - 1):
        expired.step()
    expired.step(held=("jump",), pressed=("jump",))
    advance_until(expired, lambda world: world.player.grounded, ("jump",))
    expired.step(held=("jump",))
    assert expired.player.grounded


@pytest.mark.parametrize(
    ("direction", "signs"),
    [
        (("right",), (1, 0)),
        (("right", "up"), (1, -1)),
        (("up",), (0, -1)),
        (("left", "up"), (-1, -1)),
        (("left",), (-1, 0)),
        (("left", "down"), (-1, 1)),
        (("down",), (0, 1)),
        (("right", "down"), (1, 1)),
    ],
)
def test_dash_has_two_still_ticks_and_eight_normalized_travel_steps(
    direction: tuple[str, ...], signs: tuple[int, int]
) -> None:
    world = World.from_text(room_text(spawn=(15, 8)))
    start_x, start_y = position(world)
    world.step(held=direction, pressed=("dash",))
    assert position(world) == (start_x, start_y)
    assert not world.player.dash_ready
    world.step(held=direction)
    assert position(world) == (start_x, start_y)

    previous_x, previous_y = start_x, start_y
    for travel_step in range(1, 9):
        world.step()
        x, y = position(world)
        assert hypot(x - previous_x, y - previous_y) == pytest.approx(DASH_SPEED / TICK_HZ)
        assert (world.player.state == "dash") == (travel_step < 8)
        previous_x, previous_y = x, y

    components = hypot(*signs)
    dash_distance = 8 * DASH_SPEED / TICK_HZ
    assert position(world) == pytest.approx(
        (start_x + signs[0] * dash_distance / components, start_y + signs[1] * dash_distance / components)
    )


def test_dash_requires_ground_recharge_even_after_cooldown() -> None:
    world = World.from_text(room_text(spawn=(15, 8)))
    world.step(held=("right",), pressed=("dash",))
    advance_until(world, lambda room: room.player.state != "dash")
    advance_until(world, lambda room: not room.dash_cooldown)
    assert not world.player.grounded
    assert not world.player.dash_ready

    world.step(pressed=("dash",))
    assert world.player.state != "dash"
    advance_until(world, lambda room: room.player.grounded)
    assert world.player.dash_ready


def test_dash_clips_at_floor_and_respects_cooldown_after_landing() -> None:
    world = World.from_text(room_text(spawn=(15, 13)))
    world.step(held=("down",), pressed=("dash",))
    dash_ticks = advance_until(world, lambda room: room.player.grounded)

    assert dash_ticks < 9
    assert world.player.y + world.player.h == pytest.approx(16 * 8)
    assert world.player.vy == 0
    assert world.dash_cooldown == DASH_COOLDOWN_TICKS
    assert not world.player.dash_ready
    world.step(pressed=("dash",))
    assert world.player.state == "run"

    for _ in range(DASH_COOLDOWN_TICKS - 2):
        world.step()
    assert not world.player.dash_ready
    world.step()
    assert world.player.dash_ready


def test_dash_clips_horizontal_movement_and_stops_at_wall() -> None:
    wall = [(6, row, "#") for row in range(6, 11)]
    world = World.from_text(room_text(spawn=(3, 8), features=wall))
    world.step(held=("right",), pressed=("dash",))
    dash_ticks = advance_until(world, lambda room: room.player.state != "dash")

    assert dash_ticks < 9
    assert world.player.x + world.player.w == pytest.approx(6 * 8)
    assert world.player.vx == 0


def test_wall_slide_slows_fall_and_wall_jump_points_away() -> None:
    wall = [(8, row, "#") for row in range(16)]
    world = World.from_text(room_text(spawn=(7, 7), features=wall))
    baseline = World.from_text(room_text(spawn=(7, 7)))
    for _ in range(6):
        baseline.step(held=("right",))
        world.step(held=("right",))

    assert world.player.state == "slide"
    assert 0 < world.player.vy <= WALL_SLIDE_SPEED < baseline.player.vy
    start_x, start_y = position(world)
    world.step(held=("right", "jump"), pressed=("jump",))
    assert world.player.x < start_x
    assert world.player.y < start_y
    world.step(held=("right", "jump"))
    assert world.player.vx < 0


def test_climbing_consumes_energy_and_grab_rearms_after_landing() -> None:
    wall = [(8, row, "#") for row in range(16)]
    world = World.from_text(room_text(spawn=(7, 14), features=wall))
    start_y = world.player.y
    grab_up = ("grab", "up")
    world.step(held=("right",))
    world.step(held=grab_up)
    assert world.player.state == "climb"
    assert world.player.y < start_y
    assert 0 < world.player.energy < MAX_ENERGY

    advance_until(world, lambda room: room.player.energy == 0, grab_up)
    assert world.player.state != "climb"
    world.step(held=grab_up)
    assert world.player.state != "climb"
    advance_until(world, lambda room: room.player.grounded)
    assert world.player.energy == MAX_ENERGY

    world.step(held=("jump",), pressed=("jump",))
    world.step(held=grab_up)
    assert world.player.state == "climb"


def test_spike_death_respawns_and_clears_in_progress_dash() -> None:
    world = World.from_text(room_text(spawn=(3, 8), features=[(6, 8, "^")]))
    spawn = position(world)
    world.step(held=("right",), pressed=("dash",))
    advance_until(world, lambda room: room.deaths == 1)

    assert position(world) == spawn
    assert world.player.dash_ready
    assert world.player.vx == world.player.vy == 0
    assert world.dash_ticks == world.freeze_ticks == 0
    assert world.elapsed_ticks > 0


def test_falling_out_of_room_respawns() -> None:
    world = World.from_text(room_text(floor=()))
    spawn = position(world)

    advance_until(world, lambda room: room.deaths == 1)

    assert position(world) == spawn
    assert not world.won


def test_beacon_completes_room_and_reset_starts_fresh_attempt() -> None:
    world = World.from_text(room_text(beacon=(6, 15)))
    spawn = position(world)
    end_tick = advance_until(world, lambda room: room.won, ("right",))
    world.step(held=("right",))
    assert world.won
    assert world.elapsed_ticks == end_tick

    world.reset()

    assert not world.won
    assert position(world) == spawn
    assert world.elapsed_ticks == world.deaths == 0
    assert world.player.dash_ready
