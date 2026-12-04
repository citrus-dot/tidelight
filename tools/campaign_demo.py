"""Replay every campaign room through the real game, with optional window and MP4."""

import argparse
from array import array
from collections.abc import Callable, Generator, Iterator
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
import wave

import pygame

from tidelight import app
from tidelight.audio import CueTracker, EFFECTS, RATE, SCORE_GAIN, effect_samples, score_samples
from tidelight.campaign import MAIN_ROOMS, CampaignGame
from tidelight.view import View
from tools.campaign_routes import ECHO_ROUTES, LOG_ROUTES, ROUTES, SECRET_ROUTES, Route
from tools.demo import held_frames


Keys = frozenset[str]
VIDEO_FPS = 30


def tap(action: str) -> Iterator[Keys]:
    yield frozenset()
    yield frozenset({action})


def read_pages(game: CampaignGame) -> Iterator[Keys]:
    while game.mode == "log":
        yield from tap("start")


def follow(game: CampaignGame, route: Route) -> Generator[Keys, None, set[str]]:
    assert game.mode == "play", (game.room.id, game.mode)
    losses = game.run_deaths
    events: set[str] = set()
    for held in held_frames(route):
        if game.mode != "play":
            break
        yield held
        events.update(game.audio_events)
    assert game.run_deaths == losses, f"Failed attempt in {game.room.id}"
    assert game.mode != "play", f"Input route stopped inside {game.room.id}"
    return events


def walkthrough(game: CampaignGame, *, extras: bool = True, tour: bool = False) -> Iterator[Keys]:
    """Yield physical-action sequences and check the visible result as they run."""
    if tour:
        yield from tap("settings")
        assert game.mode == "settings"
        jump = next(index for index, (label, _) in enumerate(game.settings_rows) if label == "Jump")
        for _ in range(jump):
            yield from tap("down")
        yield from tap("start")
        assert game.settings_capture
        # The native window check exercises physical delivery to this same handler.
        game.capture_binding(pygame.K_k)
        yield frozenset()
        assert game.key_label("jump") == "K"
        for _ in range(len(game.settings_rows) - jump - 1):
            yield from tap("down")
        yield from tap("start")
        assert game.key_label("jump") == "Z"
        yield from tap("back")
        assert game.mode == "title"
        yield from tap("select")
        assert game.mode == "select"
    yield from tap("start")
    yield from read_pages(game)
    if extras:
        yield from follow(game, LOG_ROUTES["dock"])
        assert game.mode == "log" and "dock" in game.progress.logs
        yield from read_pages(game)
        yield from tap("restart")

    for room in MAIN_ROOMS:
        assert game.room.id == room.id, (game.room.id, room.id)
        if tour and room.id == "intake":
            yield from demonstrate_respawn(game)
        if extras and room.branch:
            yield from follow(game, SECRET_ROUTES[room.id])
            assert game.room.id == room.branch and game.is_unlocked(room.branch)
            yield from read_pages(game)
            heard = yield from follow(game, ECHO_ROUTES.get(room.branch, ROUTES[room.branch]))
            if room.branch in ECHO_ROUTES:
                assert "echo" in heard, "The hidden hydrophone did not respond"
            assert game.mode == "room_clear" and room.branch in game.progress.cleared
            yield from tap("start")
            assert game.room.id == room.id and game.world.elapsed_ticks == 0

        yield from follow(game, ROUTES[room.id])
        assert room.id in game.progress.cleared
        if tour and room.id == "spire":
            assert game.mode == "room_clear"
            return
        if room != MAIN_ROOMS[-1]:
            assert game.mode == "room_clear"
            yield from tap("start")
        yield from read_pages(game)

    assert game.mode == "win"
    assert game.progress.hidden_ending is extras
    if extras:
        assert game.is_unlocked("overpressure"), f"Only {len(game.progress.fragments)} fragments collected"
        yield from tap("start")
        yield from tap("down")
        assert game.mode == "select" and game.rooms[game.selection].id == "overpressure"
        yield from tap("start")
        yield from read_pages(game)
        yield from follow(game, ROUTES["overpressure"])
        assert game.mode == "room_clear" and len(game.progress.cleared) == len(game.rooms)


def demonstrate_respawn(game: CampaignGame) -> Iterator[Keys]:
    losses = game.run_deaths
    for _ in range(120):
        if game.mode == "death":
            break
        yield frozenset({"right"})
    assert game.mode == "death" and game.run_deaths == losses + 1
    for _ in range(game.death_duration + 1):
        if game.mode != "death":
            break
        yield frozenset()
    assert game.mode == "play" and game.run_deaths == losses + 1


def perform(game: CampaignGame, *, extras: bool = True, tour: bool = False) -> Iterator[None]:
    previous: Keys = frozenset()
    for held in walkthrough(game, extras=extras, tour=tour):
        game.step(held, held - previous)
        previous = held
        yield


def report(game: CampaignGame) -> str:
    return (
        f"{len(game.progress.cleared)} rooms cleared, {len(game.progress.fragments)} fragments, "
        f"{len(game.progress.secrets)} hidden entrances, {game.run_deaths} losses, "
        f"{game.run_ticks} gameplay ticks"
    )


def check() -> None:
    for extras in (False, True):
        game = CampaignGame()
        for _ in perform(game, extras=extras):
            pass
        print(report(game))


def verify_window() -> None:
    key_codes = {action: key for key, action in reversed(app.KEY_ACTION.items())}

    def route(game: CampaignGame) -> Iterator[frozenset[int]]:
        for held in walkthrough(game):
            yield frozenset(key_codes[action] for action in held)

    with TemporaryDirectory(prefix="tidelight-check-") as directory:
        path = Path(directory) / "progress.json"
        game = exercise_window(path, route)
        print(report(game))
        resumed = CampaignGame(game.save)
        assert resumed.progress.cleared == game.progress.cleared
        assert resumed.progress.hidden_ending and resumed.is_unlocked("overpressure")


def exercise_window(
    path: Path, scenario: Callable[[CampaignGame], Iterator[frozenset[int]]]
) -> CampaignGame:
    base_keyboard = app.Keyboard
    game: CampaignGame
    inputs: Iterator[frozenset[int]]
    finished = False

    def create_game(save):
        nonlocal game, inputs
        game = CampaignGame(save)
        inputs = scenario(game)
        return game

    class ScriptKeyboard(base_keyboard):
        previous: frozenset[int] = frozenset()
        wait = 60

        def snapshot(self):
            nonlocal finished
            if self.wait:
                self.wait -= 1
                return super().snapshot()
            if not finished:
                try:
                    held = next(inputs)
                except StopIteration:
                    finished = True
                    print(f"{pygame.display.get_driver()} {pygame.display.get_window_size()}")
                    pygame.event.post(pygame.event.Event(pygame.QUIT))
                    held = frozenset()
                for key in sorted(self.previous - held):
                    self.handle(pygame.event.Event(pygame.KEYUP, key=key))
                for key in sorted(held - self.previous):
                    self.handle(pygame.event.Event(pygame.KEYDOWN, key=key))
                self.previous = held
            return super().snapshot()

    with patch.object(app, "CampaignGame", create_game), patch.object(app, "Keyboard", ScriptKeyboard):
        app.main(demo=False, save_path=path)
    if not finished or not path.is_file():
        raise RuntimeError("Window walkthrough did not complete")
    return game


def physical_tap(key: int) -> Iterator[frozenset[int]]:
    yield frozenset()
    yield frozenset({key})


def verify_controls_window() -> None:
    def rebind_and_dive(game: CampaignGame) -> Iterator[frozenset[int]]:
        yield from physical_tap(pygame.K_o)
        assert game.mode == "settings"
        jump = next(index for index, (label, _) in enumerate(game.settings_rows) if label == "Jump")
        for _ in range(jump):
            yield from physical_tap(pygame.K_DOWN)
        yield from physical_tap(pygame.K_RETURN)
        assert game.settings_capture
        yield from physical_tap(pygame.K_x)
        assert game.settings_capture and "used" in game.notice
        yield from physical_tap(pygame.K_ESCAPE)
        assert game.mode == "settings" and not game.settings_capture
        yield from physical_tap(pygame.K_RETURN)
        yield from physical_tap(pygame.K_k)
        assert game.key_label("jump") == "K" and not game.settings_capture
        yield from physical_tap(pygame.K_ESCAPE)
        assert game.mode == "title"

        yield from physical_tap(pygame.K_RETURN)
        while game.mode == "log":
            yield from physical_tap(pygame.K_RETURN)
        assert game.mode == "play"
        yield from physical_tap(pygame.K_z)
        assert game.world.player.grounded
        yield from physical_tap(pygame.K_k)
        assert game.world.player.vy < 0
        yield from physical_tap(pygame.K_r)

        key_codes = {"right": pygame.K_RIGHT, "jump": pygame.K_k}
        for held in held_frames(ROUTES["dock"]):
            if game.mode != "play":
                break
            yield frozenset(key_codes[action] for action in held)
        assert game.mode == "room_clear"
        yield from physical_tap(pygame.K_RETURN)
        assert game.room.id == "intake"
        for held in demonstrate_respawn(game):
            if game.mode == "death":
                start = game.world.elapsed_ticks
                assert game.death_pose is not None
                yield frozenset()
                assert game.world.elapsed_ticks == start
            else:
                yield frozenset(key_codes[action] for action in held)
        assert game.run_deaths == 1 and game.world.player.grounded

    def reload_and_reset(game: CampaignGame) -> Iterator[frozenset[int]]:
        assert game.key_label("jump") == "K" and game.resume_id == "intake"
        yield from physical_tap(pygame.K_o)
        yield from physical_tap(pygame.K_UP)
        assert game.settings_rows[game.settings_index][0] == "Restore defaults"
        yield from physical_tap(pygame.K_RETURN)
        assert game.key_label("jump") == "Z"
        yield from physical_tap(pygame.K_ESCAPE)
        assert game.mode == "title"

    with TemporaryDirectory(prefix="tidelight-controls-") as directory:
        path = Path(directory) / "progress.json"
        exercise_window(path, rebind_and_dive)
        game = exercise_window(path, reload_and_reset)
        assert CampaignGame(game.save).key_label("jump") == "Z"
        print("Remap, conflict, cancel, live jump, death, reload and defaults verified")


def soundtrack(
    path: Path, total_frames: int, chapters: list[tuple[int, int]], cues: list[tuple[int, str]]
) -> None:
    samples_per_frame = RATE // VIDEO_FPS
    tracks = {chapter: score_samples(chapter) for chapter in {chapter for _, chapter in chapters}}
    mix = array("h")
    boundaries = chapters[1:] + [(total_frames, 0)]
    for (begin, chapter), (end, _) in zip(chapters, boundaries):
        samples = tracks[chapter]
        length = (end - begin) * samples_per_frame
        for index in range(length):
            fade = min(1.0, index / 3000, (length - index) / 3000)
            mix.append(round(samples[index % len(samples)] * SCORE_GAIN * fade))

    effects = {event: effect_samples(EFFECTS[event]) for _, event in cues if event in EFFECTS}
    for frame, event in cues:
        if event in effects:
            start = frame * samples_per_frame
            for offset, value in enumerate(effects[event][:len(mix) - start]):
                index = start + offset
                mix[index] = max(-32768, min(32767, mix[index] + round(value * EFFECTS[event].volume)))
    if sys.byteorder != "little":
        mix.byteswap()
    with wave.open(str(path), "wb") as stream:
        stream.setparams((1, 2, RATE, len(mix), "NONE", "not compressed"))
        stream.writeframes(mix.tobytes())


def record(output: Path, *, tour: bool = False) -> None:
    encoder = shutil.which("ffmpeg")
    if encoder is None:
        raise RuntimeError("FFmpeg with libx264 is required to record a preview")
    if output.suffix.lower() != ".mp4" or output.exists() or output.is_symlink():
        raise ValueError("Recording needs a new .mp4 output path")

    game = CampaignGame()
    view = View()
    cue_tracker = CueTracker()
    with TemporaryDirectory(prefix=".tidelight-preview-", dir=output.parent) as directory:
        staged = Path(directory) / "campaign.mp4"
        command = [
            encoder, "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pixel_format", "rgb24",
            "-video_size", "320x180", "-framerate", str(VIDEO_FPS), "-i", "pipe:0", "-an", "-vf",
            "scale=1280:720:flags=neighbor", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(staged),
        ]
        with subprocess.Popen(command, stdin=subprocess.PIPE) as process:
            assert process.stdin is not None
            try:
                for _ in range(105):
                    process.stdin.write(pygame.image.tobytes(view.draw(game), "RGB"))
                    game.ticks += 2

                last_panel = None
                frame_index = 105
                chapters = [(0, game.room.chapter)]
                cues = []
                for tick, _ in enumerate(perform(game, extras=not tour, tour=tour), start=1):
                    if chapters[-1][1] != game.room.chapter:
                        chapters.append((frame_index, game.room.chapter))
                    cues.extend((frame_index, event) for event in cue_tracker.events(game))
                    settings_state = (game.settings_capture, game.key_label("jump")) if game.mode == "settings" else ()
                    panel = game.mode, game.room.id, game.story_index, settings_state
                    frames = int(tick % 2 == 0)
                    if panel != last_panel:
                        frames += {"log": 72, "room_clear": 39, "win": 90, "settings": 105,
                                   "select": 90 if tour else 20}.get(
                            game.mode, 0
                        )
                    last_panel = panel
                    if frames:
                        process.stdin.write(pygame.image.tobytes(view.draw(game), "RGB"))
                        # Extend reading time without changing the room or input replay.
                        for _ in range(frames - 1):
                            game.ticks += 2
                            game.transition_ticks = max(0, game.transition_ticks - 2)
                            process.stdin.write(pygame.image.tobytes(view.draw(game), "RGB"))
                        frame_index += frames
                final_frames = 90 if tour else 30
                last = pygame.image.tobytes(view.draw(game), "RGB")
                for _ in range(final_frames):
                    process.stdin.write(last)
                frame_index += final_frames
                process.stdin.close()
            except BaseException:
                process.kill()
                raise
            if process.wait() != 0:
                raise RuntimeError("FFmpeg failed to encode the campaign preview")

        score = Path(directory) / "campaign.wav"
        final = Path(directory) / "preview.mp4"
        soundtrack(score, frame_index, chapters, cues)
        subprocess.run([
            encoder, "-hide_banner", "-loglevel", "error", "-i", str(staged), "-i", str(score),
            "-c:v", "copy", "-af", "volume=3dB", "-c:a", "aac", "-b:a", "96k",
            "-movflags", "+faststart", str(final),
        ], check=True)
        # Link only after a complete encode, with no implicit replacement.
        output.hardlink_to(final)
    print(report(game))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="check normal and hidden campaign routes")
    commands.add_parser("window", help="run the hidden route in a native window with a temporary save")
    commands.add_parser("controls-window", help="verify remapping and respawn through two native launches")
    preview = commands.add_parser("record", help="capture a campaign preview from the game renderer")
    preview.add_argument("output", type=Path)
    preview.add_argument("--tour", action="store_true", help="show the main route and stop before the finale")
    args = parser.parse_args()
    if args.command == "check":
        check()
    elif args.command == "window":
        verify_window()
    elif args.command == "controls-window":
        verify_controls_window()
    else:
        record(args.output, tour=args.tour)


if __name__ == "__main__":
    main()
