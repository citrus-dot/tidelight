"""Route proofs for the refitted feeder and black-seal trials."""

import pytest

from tidelight.campaign import load_room
from tidelight.world import FeedbackCue, World
from tools.campaign_routes import Route
from tools.deep_routes import DEEP_PICKUP_ROUTES, DEEP_ROUTES, DEEP_SECRET_ROUTES, FLOOD_UPPER_ROUTE
from tools.input_script import held_frames


def replay(room_id: str, route: Route) -> tuple[World, list[FeedbackCue], list[tuple[float, float]]]:
    world = load_room(room_id)
    cues = []
    positions = []
    previous = frozenset()
    for held in held_frames(route):
        world.step(held, held - previous)
        previous = held
        cues.extend(world.feedback)
        positions.append((world.player.x, world.player.y))
        if world.won or world.deaths or "secret" in world.events:
            break
    return world, cues, positions


@pytest.mark.parametrize("take_relic", [False, True], ids=["direct", "relic"])
def test_shear_rebounds_between_the_two_gates(take_relic: bool) -> None:
    routes = DEEP_PICKUP_ROUTES if take_relic else DEEP_ROUTES
    world, cues, _ = replay("shear-garden", routes["shear-garden"])
    assert world.won and not world.deaths
    assert world.used_techniques >= {"wave_dash", "wall_bounce"}
    assert bool(world.collected_pickups["relic"]) is take_relic

    kinds = [cue.kind for cue in cues]
    rebound = kinds.index("wall_bounce")
    assert any(cue.kind == "break" and cue.x == 100 for cue in cues[:rebound])
    assert any(cue.kind == "break" and cue.x == 180 for cue in cues[rebound + 1:])
    assert cues[-1] == FeedbackCue("win", 236, 36)


def test_flood_catwalk_and_sealed_route_reach_the_same_beacon() -> None:
    lower, lower_cues, _ = replay("flood-knot", DEEP_ROUTES["flood-knot"])
    upper, upper_cues, upper_positions = replay("flood-knot", FLOOD_UPPER_ROUTE)
    assert lower.won and upper.won and lower.deaths == upper.deaths == 0
    assert lower.elapsed_ticks == 199
    assert any(cue.kind == "recharge" for cue in lower_cues)
    assert any(cue.kind == "break" and cue.x == 276 for cue in lower_cues)
    assert all(cue.kind != "break" for cue in upper_cues)
    assert any(288 < x < 298 and 52 < y < 76 for x, y in upper_positions)
    assert lower_cues[-1] == upper_cues[-1] == FeedbackCue("win", 308, 92)


def test_flood_hidden_door_stays_reachable_below_the_catwalk() -> None:
    world, cues, _ = replay("flood-knot", DEEP_SECRET_ROUTES["flood-knot"])
    assert not world.deaths and not world.won
    assert world.elapsed_ticks == 197 and world.events == ["secret"]
    assert cues[-1] == FeedbackCue("secret", 300, 148)


@pytest.mark.parametrize("room_id", ["dry-dock", "blind-pocket"])
def test_hidden_return_routes_still_recover_both_halves_of_the_lock(room_id: str) -> None:
    world, cues, _ = replay(room_id, DEEP_PICKUP_ROUTES[room_id])
    assert world.won and not world.deaths
    assert world.collected_pickups["core"] and world.collected_pickups["memo"]
    assert {cue.kind for cue in cues} >= {"core", "memo", "win"}


def test_crown_keeps_the_core_before_the_drop_under_the_canopy() -> None:
    world, cues, positions = replay("abyss-crown", DEEP_PICKUP_ROUTES["abyss-crown"])
    assert world.won and not world.deaths
    assert world.used_techniques >= {"coyote_jump", "charge_launch", "wall_bounce"}
    assert world.collected_pickups["core"] == {(10, 6)}
    assert FeedbackCue("core", 84, 52) in cues
    assert any(164 < x < 184 and 72 < y < 94 for x, y in positions)
    assert cues[-1] == FeedbackCue("win", 220, 100)


@pytest.mark.parametrize("approach", [39, 50], ids=["too-high", "too-low"])
def test_crown_dispatch_must_clear_the_roof_and_catch_the_shelf(approach: int) -> None:
    route = DEEP_ROUTES["abyss-crown"][:-3] + ((approach, "right"), (10, "right dash"), (40, "right"))
    world, _, _ = replay("abyss-crown", route)
    assert not world.won and world.deaths == 1


def test_hadal_rebound_leads_to_a_second_return_seal() -> None:
    world, cues, _ = replay("hadal-engine", DEEP_ROUTES["hadal-engine"])
    assert world.won and not world.deaths
    assert world.used_techniques >= {"super_dash", "wave_dash", "wall_bounce"}
    rebound = next(i for i, cue in enumerate(cues) if cue.kind == "wall_bounce")
    assert any(cue.kind == "break" and cue.x == 276 for cue in cues[:rebound])
    assert any(cue.kind == "break" and cue.x == 164 for cue in cues[rebound + 1:])
    assert cues[-1] == FeedbackCue("win", 124, 36)
