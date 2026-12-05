"""Persistence when several game sessions share one local save."""

import json

from tidelight.campaign import SAVE_VERSION, CampaignGame, Progress, SaveFile


def test_old_save_version_is_archived_and_replaced(tmp_path) -> None:
    path = tmp_path / "progress.json"
    path.write_text(
        json.dumps({"version": 1, "current": "dock", "cleared": ["dock"]}),
        encoding="utf-8",
    )

    save = SaveFile(path)
    assert save.read() == Progress()
    assert (tmp_path / "progress.json.v1.bak").exists()

    save.write(Progress(current="intake"))
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["version"] == SAVE_VERSION
    assert CampaignGame(SaveFile(path)).progress.current == "intake"


def test_title_setting_from_a_stale_game_keeps_new_progress(tmp_path) -> None:
    path = tmp_path / "progress.json"
    playing = CampaignGame(SaveFile(path))
    idle = CampaignGame(SaveFile(path))
    playing.progress.current = "intake"
    playing.progress.cleared.add("dock")
    playing.progress.fragments.add("dock")
    playing.save.write(playing.progress)

    idle.step(("mute",), ("mute",))

    saved = CampaignGame(SaveFile(path))
    assert saved.progress.cleared == {"dock"}
    assert saved.progress.fragments == {"dock"}
    assert saved.progress.muted
    assert saved.resume_id == "intake"
    assert idle.room.id == "dock"


def test_sessions_merge_discoveries_and_keep_faster_times(tmp_path) -> None:
    path = tmp_path / "progress.json"
    SaveFile(path).write(Progress(cleared={"dock"}, best={"dock": 160}))
    first = SaveFile(path)
    second = SaveFile(path)
    first_progress = first.read()
    second_progress = second.read()

    first_progress.cleared.add("annex")
    first_progress.fragments.add("service")
    first_progress.logs.add("service")
    first_progress.secrets.add("annex")
    first_progress.briefings.add("annex")
    first_progress.best["dock"] = 100
    first_progress.hidden_ending = True
    first.write(first_progress)

    second_progress.cleared.add("observatory")
    second_progress.fragments.add("vault")
    second_progress.logs.add("vault")
    second_progress.secrets.add("observatory")
    second_progress.briefings.add("observatory")
    second_progress.best.update({"dock": 129, "observatory": 201})
    second.write(second_progress)

    saved = SaveFile(path).read()
    assert saved.cleared == {"dock", "annex", "observatory"}
    assert saved.fragments == saved.logs == {"service", "vault"}
    assert saved.secrets == saved.briefings == {"annex", "observatory"}
    assert saved.best == {"dock": 100, "observatory": 201}
    assert saved.hidden_ending
    assert second_progress == saved


def test_sessions_apply_only_their_own_scalar_changes(tmp_path) -> None:
    path = tmp_path / "progress.json"
    first = SaveFile(path)
    second = SaveFile(path)
    first_progress = first.read()
    second_progress = second.read()

    first_progress.assist = True
    first_progress.muted = True
    first.write(first_progress)
    second_progress.current = "intake"
    second_progress.reduced_motion = True
    second.write(second_progress)

    saved = SaveFile(path).read()
    assert saved.current == "intake"
    assert saved.assist and saved.muted and saved.reduced_motion
    assert not second_progress.assist and not second_progress.muted

    first_progress.muted = False
    first.write(first_progress)
    saved = SaveFile(path).read()
    assert saved.current == "intake"
    assert saved.assist and saved.reduced_motion
    assert not saved.muted


def test_existing_save_corrupted_mid_session_stays_untouched(tmp_path) -> None:
    path = tmp_path / "progress.json"
    save = SaveFile(path)
    save.write(Progress(cleared={"dock"}))
    game = CampaignGame(save)
    corrupt_contents = b"{incomplete, \xff"
    path.write_bytes(corrupt_contents)

    game.step(("motion",), ("motion",))

    assert path.read_bytes() == corrupt_contents
    assert game.progress.reduced_motion
    assert "Cannot read save" in game.notice
