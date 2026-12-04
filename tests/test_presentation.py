"""Campaign motion alters the canvas without altering the route."""

import pygame

from tidelight.campaign import CampaignGame
from tidelight.view import View
from tools.campaign_demo import walkthrough

from test_death_transition import enter_hazard_room, strike_spikes


def test_reduced_motion_stabilizes_title_lamp() -> None:
    game = CampaignGame()
    view = View()

    def frame(tick: int) -> bytes:
        game.ticks = tick
        return pygame.image.tobytes(view.draw(game), "RGB")

    assert frame(0) != frame(60)
    game.step(pressed={"motion"})
    assert game.progress.reduced_motion
    assert frame(0) == frame(60)


def test_reduced_motion_preserves_route_progress_and_timing() -> None:
    full = CampaignGame()
    reduced = CampaignGame()
    reduced.progress.reduced_motion = True
    previous = frozenset()
    for held in walkthrough(full, extras=False):
        pressed = held - previous
        full.step(held, pressed)
        reduced.step(held, pressed)
        previous = held
        assert reduced.mode == full.mode
        assert reduced.room.id == full.room.id
        assert reduced.world.elapsed_ticks == full.world.elapsed_ticks
        assert (reduced.world.player.x, reduced.world.player.y) == (full.world.player.x, full.world.player.y)
    assert full.mode == reduced.mode == "win"
    assert reduced.progress.cleared == full.progress.cleared
    assert reduced.run_ticks == full.run_ticks


def test_bundled_fonts_draw_title_chart_dialogue_and_settings_without_system_fonts(monkeypatch) -> None:
    def unexpected(*args, **kwargs):
        raise AssertionError("campaign used a system font")

    monkeypatch.setattr(pygame.font, "SysFont", unexpected)
    game = CampaignGame()
    view = View()
    assert view.draw(game).get_size() == (320, 180)
    game.step(pressed={"select"})
    assert game.mode == "select" and view.draw(game).get_size() == (320, 180)
    game.step(pressed={"back"})
    game.step(pressed={"settings"})
    assert game.mode == "settings" and view.draw(game).get_size() == (320, 180)
    game.step(pressed={"back"})
    game.step(pressed={"start"})
    assert game.mode == "log" and view.draw(game).get_size() == (320, 180)


def test_menu_transition_is_visible_and_does_not_block_keyboard() -> None:
    game = CampaignGame()
    view = View()
    view.draw(game)
    game.step(pressed={"select"})
    blended = pygame.image.tobytes(view.draw(game), "RGB")
    settled = pygame.image.tobytes(View().draw(game), "RGB")
    assert blended != settled

    game.step(pressed={"down"})
    assert game.selection == 4
    game.step(pressed={"back"})
    assert game.mode == "title"
    assert view.draw(game).get_size() == (320, 180)


def test_death_draws_blackout_before_revealing_spawn() -> None:
    game = enter_hazard_room()
    strike_spikes(game)
    view = View()
    start = view.draw(game).copy()
    for _ in range(20):
        game.step()
    blackout = view.draw(game).copy()
    for _ in range(13):
        game.step()
    reveal = view.draw(game).copy()

    sample = (150, 48)
    assert sum(blackout.get_at(sample)[:3]) < sum(start.get_at(sample)[:3])
    assert sum(blackout.get_at(sample)[:3]) < sum(reveal.get_at(sample)[:3])
    assert game.mode == "death" and game.death_ticks == 33
    game.step()
    assert game.mode == "play"
