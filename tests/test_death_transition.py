"""Check the campaign death sequence without altering the World replay path."""

import pytest

from tidelight.app import Game, load_world
from tidelight.campaign import CampaignGame
from tidelight.world import TILE_SIZE


def enter_hazard_room(*, reduced_motion: bool = False) -> CampaignGame:
    game = CampaignGame()
    game.progress.cleared.add("dock")
    game.progress.current = "intake"
    game.progress.reduced_motion = reduced_motion
    game.step(pressed={"start"})
    assert game.mode == "play"
    return game


def strike_spikes(game: CampaignGame) -> tuple[float, float]:
    spawn = game.world.player.x, game.world.player.y
    column, row = next(
        (column, row)
        for row, line in enumerate(game.world.tiles)
        for column, tile in enumerate(line)
        if tile == "^"
    )
    player = game.world.player
    player.x = column * TILE_SIZE + 1
    player.y = row * TILE_SIZE - 2
    player.facing = -1

    game.step()

    assert game.mode == "death"
    assert game.death_pose is not None
    assert game.death_pose.x == player.x
    assert game.death_pose.y == player.y
    assert game.death_pose.facing == -1
    assert (game.death_pose.x, game.death_pose.y) != spawn
    assert (game.world.player.x, game.world.player.y) == spawn
    return spawn


@pytest.mark.parametrize("reduced_motion", [False, True])
def test_death_runs_34_renderable_phases_and_ignores_action_edges(reduced_motion: bool) -> None:
    game = enter_hazard_room(reduced_motion=reduced_motion)
    spawn = strike_spikes(game)
    assert game.death_duration == 34
    assert game.death_ticks == 0
    assert game.audio_events.count("death") == 1
    assert game.world.elapsed_ticks == game.run_ticks == 1
    assert game.world.deaths == game.run_deaths == 1

    for phase in range(1, game.death_duration):
        game.step(held={"right", "jump", "dash"}, pressed={"jump", "dash"})
        assert game.mode == "death" and game.death_ticks == phase
        assert not game.audio_events
        assert game.world.elapsed_ticks == game.run_ticks == 1
        assert game.world.deaths == game.run_deaths == 1
        assert (game.world.player.x, game.world.player.y) == spawn

    game.step(held={"right", "jump", "dash"}, pressed={"jump", "dash"})
    assert game.mode == "play" and game.death_pose is None
    assert game.world.elapsed_ticks == game.run_ticks == 1

    game.step(held={"right", "jump", "dash"})
    assert game.world.elapsed_ticks == game.run_ticks == 2
    assert game.world.player.x > spawn[0] and game.world.player.y == spawn[1]
    assert game.world.player.grounded and game.world.player.dash_ready
    assert "jump" not in game.world.events and "dash" not in game.world.events


def test_pause_preserves_the_death_phase_and_resumes_its_animation() -> None:
    game = enter_hazard_room()
    strike_spikes(game)
    for _ in range(7):
        game.step()
    phase = game.death_ticks
    pose = game.death_pose

    game.step(pressed={"back"})
    assert game.mode == "pause"
    assert game.death_ticks == phase and game.death_pose == pose
    for _ in range(10):
        game.step(held={"right"})
    assert game.death_ticks == phase and game.world.elapsed_ticks == 1

    game.step(pressed={"back", "dash"})
    assert game.mode == "death" and game.death_ticks == phase
    game.step()
    assert game.death_ticks == phase + 1
    assert not game.world.dash_buffer_ticks


def test_explicit_restart_can_cut_the_death_animation_short() -> None:
    game = enter_hazard_room()
    spawn = strike_spikes(game)
    game.step(pressed={"restart", "jump"})
    assert game.mode == "play" and game.room.id == "intake"
    assert game.death_pose is None and game.death_ticks == 0
    assert game.world.elapsed_ticks == 0 and game.world.deaths == 0
    assert game.run_deaths == 1
    game.step(held={"jump"})
    assert game.world.player.grounded and game.world.player.y == spawn[1]


def test_fall_pose_records_the_edge_of_the_view_before_respawn() -> None:
    game = enter_hazard_room()
    spawn = game.world.player.x, game.world.player.y
    game.world.player.y = game.world.height * TILE_SIZE
    game.step()
    assert game.mode == "death"
    assert game.death_pose is not None
    assert game.death_pose.y >= game.world.height * TILE_SIZE
    assert (game.world.player.x, game.world.player.y) == spawn


def test_classroom_demo_keeps_its_instant_respawn_and_simulation_clock() -> None:
    world = load_world()
    game = Game(world)
    game.step(pressed={"start"})
    spawn = world.player.x, world.player.y
    for _ in range(85):
        game.step(held={"right"})
        if world.deaths:
            break
    assert game.mode == "play" and world.deaths == 1
    assert world.death_pose is not None
    assert (world.player.x, world.player.y) == spawn
    elapsed = world.elapsed_ticks
    game.step(held={"right"})
    assert world.elapsed_ticks == elapsed + 1
    assert world.player.x > spawn[0]
