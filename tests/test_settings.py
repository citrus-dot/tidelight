"""Physical key capture, fixed menu controls, and saved settings."""

import pygame

from tidelight.app import Keyboard, advance_input
from tidelight.campaign import CampaignGame, Progress, SaveFile


def key(kind: int, code: int, *, repeat: bool = False) -> pygame.event.Event:
    return pygame.event.Event(kind, key=code, repeat=repeat)


def send(game: CampaignGame, keyboard: Keyboard, *events: pygame.event.Event) -> None:
    keyboard.configure(game)
    for event in events:
        keyboard.handle(event)
    advance_input(game, keyboard)


def tap(game: CampaignGame, keyboard: Keyboard, code: int) -> None:
    send(game, keyboard, key(pygame.KEYDOWN, code), key(pygame.KEYUP, code))


def go_down(game: CampaignGame, keyboard: Keyboard, count: int) -> None:
    for _ in range(count):
        tap(game, keyboard, pygame.K_DOWN)


def test_settings_capture_queues_physical_keys_and_persists(tmp_path) -> None:
    path = tmp_path / "progress.json"
    game = CampaignGame(SaveFile(path))
    keyboard = Keyboard()
    tap(game, keyboard, pygame.K_o)
    assert game.mode == "settings"
    go_down(game, keyboard, 4)
    assert game.settings_rows[game.settings_index] == ("Move right", "Right / D")

    # These arrive in one display frame and get processed in order.
    send(game, keyboard, key(pygame.KEYDOWN, pygame.K_RETURN), key(pygame.KEYUP, pygame.K_RETURN),
         key(pygame.KEYDOWN, pygame.K_k), key(pygame.KEYUP, pygame.K_k))
    assert game.settings_capture
    advance_input(game, keyboard)
    assert not game.settings_capture
    assert game.settings_rows[game.settings_index] == ("Move right", "K")

    reopened = CampaignGame(SaveFile(path))
    assert reopened.progress.bindings == {"right": pygame.K_k}
    assert reopened.key_label("right") == "K"
    assert game.notice == "Move right: K."
    tap(game, keyboard, pygame.K_ESCAPE)
    assert game.mode == "title" and not game.notice


def test_rebinding_from_pause_cannot_leak_the_captured_key_into_play() -> None:
    game = CampaignGame()
    keyboard = Keyboard()
    tap(game, keyboard, pygame.K_RETURN)
    while game.mode == "log":
        tap(game, keyboard, pygame.K_RETURN)
    tap(game, keyboard, pygame.K_ESCAPE)
    assert game.mode == "pause"
    tap(game, keyboard, pygame.K_o)
    go_down(game, keyboard, 4)
    tap(game, keyboard, pygame.K_RETURN)
    send(game, keyboard, key(pygame.KEYDOWN, pygame.K_k))
    assert not game.settings_capture

    tap(game, keyboard, pygame.K_ESCAPE)
    assert game.mode == "pause"
    tap(game, keyboard, pygame.K_RETURN)
    assert game.mode == "play"
    start = game.world.player.x
    for _ in range(3):
        advance_input(game, keyboard)
    assert game.world.player.x == start

    tap(game, keyboard, pygame.K_RIGHT)
    assert game.world.player.x == start
    send(game, keyboard, key(pygame.KEYUP, pygame.K_k))
    send(game, keyboard, key(pygame.KEYDOWN, pygame.K_k))
    assert game.world.player.x > start

    tap(game, keyboard, pygame.K_ESCAPE)
    tap(game, keyboard, pygame.K_o)
    go_down(game, keyboard, 1)
    assert game.settings_rows[game.settings_index][0] == "Reduced motion"


def test_remapped_interact_reads_radio_and_remapped_jump_resumes_it(tmp_path) -> None:
    save = SaveFile(tmp_path / "progress.json")
    save.write(Progress(bindings={"interact": pygame.K_f, "jump": pygame.K_k}))
    game = CampaignGame(save)
    keyboard = Keyboard()
    tap(game, keyboard, pygame.K_RETURN)
    tap(game, keyboard, pygame.K_f)
    assert game.mode == "log" and game.story_index == 1
    while game.mode == "log":
        tap(game, keyboard, pygame.K_f)

    column, row = next((column, row) for row, line in enumerate(game.world.tiles)
                       for column, tile in enumerate(line) if tile == "L")
    game.world.player.x = column * 8
    game.world.player.y = row * 8 - 2
    tap(game, keyboard, pygame.K_e)
    assert game.mode == "play"
    tap(game, keyboard, pygame.K_f)
    assert game.mode == "log" and game.progress.logs == {"dock"}

    send(game, keyboard, key(pygame.KEYDOWN, pygame.K_f), key(pygame.KEYDOWN, pygame.K_k),
         key(pygame.KEYUP, pygame.K_f), key(pygame.KEYUP, pygame.K_k))
    assert game.mode == "play"
    advance_input(game, keyboard)
    assert game.world.player.vy < 0


def test_gameplay_direction_override_keeps_chart_arrows_available() -> None:
    game = CampaignGame()
    keyboard = Keyboard()
    game.progress.bindings["down"] = pygame.K_k
    tap(game, keyboard, pygame.K_TAB)
    assert game.mode == "select"
    selected = game.selection
    tap(game, keyboard, pygame.K_k)
    assert game.selection == selected
    tap(game, keyboard, pygame.K_DOWN)
    assert game.selection != selected


def test_invalid_capture_cancel_and_restore_defaults(tmp_path) -> None:
    save = SaveFile(tmp_path / "progress.json")
    save.write(Progress(assist=True, muted=True, reduced_motion=True, bindings={"right": pygame.K_k}))
    game = CampaignGame(save)
    keyboard = Keyboard()
    tap(game, keyboard, pygame.K_o)
    go_down(game, keyboard, 7)
    tap(game, keyboard, pygame.K_RETURN)
    tap(game, keyboard, pygame.K_x)
    assert game.settings_capture and "used by Dash" in game.notice
    tap(game, keyboard, pygame.K_RETURN)
    assert game.settings_capture and "reserved" in game.notice
    tap(game, keyboard, pygame.K_ESCAPE)
    assert game.mode == "settings" and not game.settings_capture
    assert game.key_label("jump") == "Z"

    go_down(game, keyboard, 5)
    assert game.settings_rows[game.settings_index][0] == "Restore defaults"
    tap(game, keyboard, pygame.K_RETURN)
    assert game.key_label("right") == "Right" and not game.progress.bindings
    assert game.settings_rows[:3] == (("Assist", "Off"), ("Reduced motion", "Off"), ("Sound", "On"))
    saved = save.read()
    assert not saved.bindings and not saved.assist and not saved.reduced_motion and not saved.muted


def test_capture_ignores_repeat_and_clears_queued_key_on_focus_loss() -> None:
    game = CampaignGame()
    keyboard = Keyboard()
    tap(game, keyboard, pygame.K_o)
    go_down(game, keyboard, 7)
    tap(game, keyboard, pygame.K_RETURN)
    send(game, keyboard, key(pygame.KEYDOWN, pygame.K_k, repeat=True))
    assert game.settings_capture

    send(game, keyboard, key(pygame.KEYDOWN, pygame.K_k), pygame.event.Event(pygame.WINDOWFOCUSLOST))
    assert game.settings_capture and not game.progress.bindings
    tap(game, keyboard, pygame.K_k)
    assert not game.settings_capture and game.key_label("jump") == "K"


def test_old_and_invalid_binding_fields_leave_default_keys_available() -> None:
    payload = Progress(cleared={"dock"}).encode()
    payload.pop("bindings")
    assert Progress.decode(payload).bindings == {}
    for invalid in ([], {"dash": 2**80}, {"dash": pygame.K_o}, {"dash": pygame.K_z}, {"nope": pygame.K_k}):
        restored = Progress.decode(payload | {"bindings": invalid})
        assert restored.bindings == {} and restored.cleared == {"dock"}


def test_shared_save_merges_different_actions_and_rejects_cross_session_collisions(tmp_path) -> None:
    path = tmp_path / "progress.json"
    first, second = SaveFile(path), SaveFile(path)
    first_progress, second_progress = first.read(), second.read()
    first_progress.bindings["right"] = pygame.K_k
    first.write(first_progress)
    second_progress.bindings["dash"] = pygame.K_i
    second.write(second_progress)
    expected = {"right": pygame.K_k, "dash": pygame.K_i}
    assert SaveFile(path).read().bindings == expected

    first_progress.bindings["grab"] = pygame.K_i
    first.write(first_progress)
    assert "Key conflict" in first.warning
    assert first_progress.bindings == SaveFile(path).read().bindings == expected

    second_progress.bindings.clear()
    second.write(second_progress)
    assert SaveFile(path).read().bindings == {"right": pygame.K_k}
