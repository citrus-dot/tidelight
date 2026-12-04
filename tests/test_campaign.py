"""Campaign flow and progress across fresh room instances."""

import pytest

from tidelight.campaign import ADVANCED_ROOMS, MAIN_ROOMS, TECHNIQUES, CampaignGame, Progress, SaveFile, load_room
from tidelight.story import CHART_ROWS, ROOMS
from tools.campaign_demo import perform, pressure_course, replay
from tools.campaign_routes import FRAGMENT_ROUTES, LOG_ROUTES, SECRET_ROUTES
from tools.demo import held_frames


def press(game: CampaignGame, *actions: str) -> None:
    game.step(actions, actions)


def dismiss(game: CampaignGame) -> None:
    while game.mode == "log":
        press(game, "start")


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
    assert len(ROOMS) == 19
    assert tuple(map(len, CHART_ROWS)) == (4, 4, 4, 3, 4)
    assert {chapter: sum(room.chapter == chapter for room in MAIN_ROOMS) for chapter in (1, 2, 3)} == {
        1: 4, 2: 4, 3: 4,
    }
    assert all((load_room(room).width, load_room(room).height) == (40, 22) for room in ROOMS)
    assert {room.id for room in ROOMS if game.is_unlocked(room.id)} == {"dock"}


def test_progression_boundary_does_not_apply_transition_input_to_new_room(tmp_path) -> None:
    path = tmp_path / "progress.json"
    game = CampaignGame(SaveFile(path))
    start(game)
    touch(game, "B")
    assert game.mode == "room_clear"
    assert game.is_unlocked("intake")
    assert game.resume_id == "intake"

    press(game, "start", "right", "dash")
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
    assert "42 minutes" in game.story[0][1]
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
    assert game.room.id == "annex" and game.is_unlocked("annex")
    arrival = game.visual_cues[-1]
    assert (arrival.room_id, arrival.cue.kind, arrival.tick) == ("service", "secret", game.room_started)
    dismiss(game)
    touch(game, "B")
    assert "annex" in game.progress.cleared
    press(game, "start")
    assert game.room.id == "service"
    assert game.world.elapsed_ticks == 0
    assert "service" not in game.progress.cleared
    assert CampaignGame(save).is_unlocked("annex")


def test_pressure_course_unlocks_and_saves_without_changing_story_resume(tmp_path) -> None:
    save = SaveFile(tmp_path / "pressure.json")
    save.write(Progress(current="service", cleared={"dock", "intake", "plenum"}))
    game = CampaignGame(save)
    assert not any(game.is_unlocked(room.id) for room in ADVANCED_ROOMS)
    start(game)
    touch(game, "B")
    assert [room.id for room in ADVANCED_ROOMS if game.is_unlocked(room.id)] == ["hyper-lock"]
    for _ in replay(game, pressure_course(game)):
        pass

    assert game.attempt_moves == TECHNIQUES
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

    press(game, "select")
    press(game, "start")
    touch(game, "B")
    assert game.progress.best["dock"] == 1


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
    assert set(FRAGMENT_ROUTES) == {room.id for room in ROOMS if not room.advanced}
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
