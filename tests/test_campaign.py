"""Campaign flow and progress across fresh room instances."""

import pytest

from tidelight.campaign import (
    ADVANCED_ROOMS, ARCHIVE_ITEMS, EXPEDITION_ROOMS, FRAGMENT_ROOMS, HADAL_KEYS, MAIN_ROOMS,
    TECHNIQUES, CampaignGame, Progress, SaveFile, load_room,
)
from tidelight.story import CHART_ROWS, ROOMS
from tools.campaign_demo import chart_dive, expedition, perform, pressure_course, replay
from tools.campaign_routes import FRAGMENT_ROUTES, LOG_ROUTES, ROUTES, SECRET_ROUTES
from tools.input_script import held_frames


def press(game: CampaignGame, *actions: str) -> None:
    game.step(actions, actions)


def dismiss(game: CampaignGame) -> None:
    while game.mode == "log":
        press(game, "start")


def cross(game: CampaignGame) -> None:
    assert game.passage is not None
    for _ in range(game.passage.duration - game.passage.elapsed):
        game.step()
    assert game.passage is None


def touch(game: CampaignGame, marker: str, *, interact: bool = False) -> None:
    col, row = next((col, row) for row, line in enumerate(game.world.tiles) for col, tile in enumerate(line)
                    if tile == marker)
    game.world.player.x = col * 8 + 1
    game.world.player.y = row * 8
    if interact:
        press(game, "interact")
    else:
        game.step()


def start(game: CampaignGame) -> None:
    press(game, "start")
    dismiss(game)


def test_bundled_map_catalog_and_locks() -> None:
    game = CampaignGame()
    assert len(MAIN_ROOMS) == 12
    assert len(ROOMS) == 28
    assert tuple(map(len, CHART_ROWS)) == (4, 4, 4, 3, 4, 3, 4, 2)
    assert {chapter: sum(room.chapter == chapter for room in MAIN_ROOMS) for chapter in (1, 2, 3)} == {
        1: 4, 2: 4, 3: 4,
    }
    assert all((load_room(room).width, load_room(room).height) == (40, 22) for room in ROOMS)
    assert {room.id for room in ROOMS if game.is_unlocked(room.id)} == {"dock"}


def test_progression_boundary_does_not_apply_transition_input_to_new_room(tmp_path) -> None:
    path = tmp_path / "progress.json"
    game = CampaignGame(SaveFile(path))
    start(game)
    old_world = game.world
    touch(game, "B")
    assert game.mode == "passage" and game.room.id == "dock"
    assert game.is_unlocked("intake")
    assert game.resume_id == "intake"
    assert game.passage.target_room.id == "intake"
    assert game.passage.source_world is old_world
    assert game.passage.target_world.elapsed_ticks == 0

    press(game, "start", "right", "dash")
    assert game.mode == "passage" and game.world is old_world
    cross(game)
    assert game.world.elapsed_ticks == 0
    assert game.world.player.dash_ready
    assert game.room.id == "intake"
    assert CampaignGame(SaveFile(path)).resume_id == "intake"


def test_fragments_logs_and_pause_survive_room_restart(tmp_path) -> None:
    path = tmp_path / "state.json"
    game = CampaignGame(SaveFile(path))
    start(game)
    touch(game, "*")
    assert game.progress.fragments == {"dock"}
    touch(game, "L", interact=True)
    assert game.mode == "log"
    assert game.progress.logs == {"dock"}
    dismiss(game)

    press(game, "back")
    assert game.mode == "pause"
    timer = game.world.elapsed_ticks
    game.step(("right",))
    assert game.world.elapsed_ticks == timer
    press(game, "journal")
    assert any("42 minutes" in line for _, line in game.story)
    dismiss(game)
    assert game.mode == "pause"
    press(game, "start")
    press(game, "restart")
    assert game.world.elapsed_ticks == 0
    assert len(game.world.fragments) == 1
    assert CampaignGame(SaveFile(path)).progress.fragments == {"dock"}


def test_branch_unlock_returns_to_main_path_and_persists(tmp_path) -> None:
    save = SaveFile(tmp_path / "progress.json")
    save.write(Progress(current="service", cleared={"dock", "intake", "plenum"}))
    game = CampaignGame(save)
    start(game)
    assert not game.is_unlocked("annex")
    touch(game, "?", interact=True)
    assert game.room.id == "service" and game.is_unlocked("annex")
    departure = game.visual_cues[-1]
    assert (departure.room_id, departure.cue.kind, departure.tick) == ("service", "secret", game.ticks)
    parent = game.world
    parent_position = parent.player.x, parent.player.y
    parent_time = parent.elapsed_ticks
    cross(game)
    assert game.room.id == "annex"
    dismiss(game)
    touch(game, "B")
    assert "annex" in game.progress.cleared and game.mode == "room_clear"
    press(game, "start")
    assert game.passage.target_world is parent
    cross(game)
    assert game.room.id == "service"
    assert game.world is parent and game.world.elapsed_ticks == parent_time
    assert (game.world.player.x, game.world.player.y) == parent_position
    assert "service" not in game.progress.cleared
    assert CampaignGame(save).is_unlocked("annex")


def test_pressure_course_unlocks_and_saves_without_changing_story_resume(tmp_path) -> None:
    save = SaveFile(tmp_path / "pressure.json")
    save.write(Progress(current="service", cleared={"dock", "intake", "plenum"}))
    game = CampaignGame(save)
    assert not any(game.is_unlocked(room.id) for room in ADVANCED_ROOMS)
    start(game)
    touch(game, "B")
    assert game.passage.link.kind == "chapter" and game.passage.chapter_lines
    assert "vent" not in game.progress.briefings
    cross(game)
    assert game.mode == "play" and "vent" in game.progress.briefings
    assert "Pressure course opened" in game.notice
    assert [room.id for room in ADVANCED_ROOMS if game.is_unlocked(room.id)] == ["hyper-lock"]
    for _ in replay(game, pressure_course(game)):
        pass

    assert TECHNIQUES <= game.attempt_moves
    assert game.run_deaths == 0
    reloaded = CampaignGame(save)
    assert reloaded.resume_id == "vent"
    assert {room.id for room in ADVANCED_ROOMS} <= reloaded.progress.best.keys()
    assert not reloaded.progress.secrets and not reloaded.progress.hidden_ending
    assert not reloaded.is_unlocked("overpressure")


def test_ending_and_bonus_require_independent_discoveries(tmp_path) -> None:
    save = SaveFile(tmp_path / "progress.json")
    cleared = {room.id for room in MAIN_ROOMS[:-1]}
    fragments = {room.id for room in MAIN_ROOMS[:8]}
    save.write(Progress(current="beacon", cleared=cleared, fragments=fragments))
    game = CampaignGame(save)
    start(game)
    assert not game.is_unlocked("overpressure")
    touch(game, "B")
    assert not game.progress.hidden_ending
    assert game.is_unlocked("overpressure")
    dismiss(game)
    assert game.mode == "win"

    game.progress.cleared.update({"annex", "observatory"})
    press(game, "back")
    start(game)
    touch(game, "B")
    assert game.progress.hidden_ending
    assert game.story[-1][0] == "KEEL-7"
    assert any(speaker == "NEREID-3" for speaker, _ in game.story)
    assert CampaignGame(save).progress.hidden_ending


def test_assist_and_presentation_settings_save_without_awarding_standard_time(tmp_path) -> None:
    save = SaveFile(tmp_path / "progress.json")
    game = CampaignGame(save)
    start(game)
    press(game, "assist", "motion", "mute")
    assert game.world.assist
    press(game, "assist")
    assert not game.world.assist
    touch(game, "B")
    assert "dock" not in game.progress.best
    saved = CampaignGame(save).progress
    assert not saved.assist and saved.reduced_motion and saved.muted

    cross(game)
    for _ in replay(game, chart_dive(game, "dock")):
        pass
    touch(game, "B")
    assert game.progress.best["dock"] == 1


def test_reduced_motion_passage_can_pause_without_consuming_inputs() -> None:
    game = CampaignGame()
    game.progress.reduced_motion = True
    start(game)
    touch(game, "B")
    passage = game.passage
    assert passage is not None and passage.duration > 1
    game.step()
    press(game, "back")
    assert game.mode == "pause" and game.passage is passage
    for _ in range(passage.duration + 1):
        game.step()
    assert passage.elapsed == 1 and game.room.id == "dock"
    press(game, "start", "dash")
    assert game.mode == "passage"
    cross(game)
    assert game.room.id == "intake" and game.world.player.dash_ready


def test_corrupt_progress_is_available_for_recovery(tmp_path) -> None:
    path = tmp_path / "progress.json"
    path.write_text("{partial", encoding="utf-8")
    game = CampaignGame(SaveFile(path))
    start(game)
    touch(game, "B")
    assert "Cannot read save" in game.notice
    assert game.is_unlocked("intake")
    assert path.read_text(encoding="utf-8") == "{partial"


@pytest.mark.parametrize("extras", [False, True], ids=["main", "hidden"])
def test_complete_playable_campaign_from_title(extras: bool) -> None:
    game = CampaignGame()
    for _ in perform(game, extras=extras):
        pass
    assert game.run_deaths == 0
    assert len(game.progress.cleared) == (15 if extras else 12)
    assert game.progress.hidden_ending is extras


def test_every_authored_optional_route_is_reachable() -> None:
    assert set(FRAGMENT_ROUTES) == FRAGMENT_ROOMS
    for routes, result in ((FRAGMENT_ROUTES, "fragment"), (LOG_ROUTES, "log"), (SECRET_ROUTES, "secret")):
        for room_id, route in routes.items():
            world = load_room(room_id)
            previous = frozenset()
            events = set()
            for held in held_frames(route):
                world.step(held, held - previous)
                events.update(world.events)
                previous = held
            assert result in events and world.deaths == 0, (room_id, result)
            if result == "fragment":
                assert world.won, room_id


def test_refit_main_route_can_use_only_the_basic_move_set() -> None:
    for room in MAIN_ROOMS:
        world = load_room(room)
        world.advanced_moves = world.neutral_jumps = world.super_dashes = False
        previous = frozenset()
        for held in held_frames(ROUTES[room.id]):
            world.step(held, held - previous)
            previous = held
        assert world.won and not world.deaths, room.id


def test_archive_catalog_matches_authored_pickups() -> None:
    assert len(ARCHIVE_ITEMS) == 8
    for room in ROOMS:
        world = load_room(room)
        assert {kind for kind, cells in world.pickup_positions.items() if cells} == {item.kind for item in room.items}
        assert all(len(cells) <= 1 for cells in world.pickup_positions.values())


def test_hadal_trials_require_both_hidden_keys_and_prerequisites() -> None:
    game = CampaignGame()
    game.progress.cleared.update({"flood-knot", "abyss-crown"})
    assert not game.is_unlocked("abyss-crown")
    game.progress.collectibles.update({"dry-dock:core", "abyss-crown:core"})
    assert not game.is_unlocked("abyss-crown")
    game.progress.collectibles.add("blind-pocket:core")
    assert game.is_unlocked("abyss-crown") and game.is_unlocked("hadal-engine")
    game.progress.cleared.remove("abyss-crown")
    assert not game.is_unlocked("hadal-engine")


def test_archive_reward_survives_reload_and_can_be_replayed(tmp_path) -> None:
    save = SaveFile(tmp_path / "archive.json")
    missing = "lip-work:relic"
    save.write(Progress(fragments=set(FRAGMENT_ROOMS), collectibles=set(ARCHIVE_ITEMS) - {missing},
                        cleared={"surge-lock"}))
    game = CampaignGame(SaveFile(save.path))
    for _ in replay(game, chart_dive(game, "lip-work")):
        pass
    touch(game, "r")
    assert game.collection_complete and game.mode == "archive_complete"
    assert {"relic", "archive_complete"} <= set(game.audio_events)
    press(game, "start")
    assert game.mode == "play"
    press(game, "restart")
    touch(game, "r")
    assert game.mode == "play" and "relic" not in game.audio_events

    reloaded = CampaignGame(SaveFile(save.path))
    assert reloaded.collection_complete
    press(reloaded, "journal")
    assert any(speaker == "LIP GAUGE" for speaker, _ in reloaded.story)
    press(reloaded, "journal")
    assert reloaded.mode == "archive_complete"
    press(reloaded, "back")
    assert reloaded.using_archive


def test_full_expedition_runs_from_new_save() -> None:
    game = CampaignGame()
    for _ in perform(game):
        pass
    for _ in replay(game, pressure_course(game)):
        pass
    for _ in replay(game, expedition(game)):
        pass
    assert len(game.progress.cleared) == 28 and game.run_deaths == 0
    assert HADAL_KEYS <= game.progress.collectibles and game.collection_count == 23
    assert {room.id for room in EXPEDITION_ROOMS} <= game.progress.best.keys()
