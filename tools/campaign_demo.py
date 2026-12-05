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
from tidelight.audio import CueTracker, EFFECTS, RATE, SCORE_GAIN, ambience_chapter, effect_samples, score_samples
from tidelight.campaign import (
    ADVANCED_ROOMS, ARCHIVE_ITEMS, COURSE_ENTRY, EXPEDITION_ROOMS, FRAGMENT_ROOMS, HADAL_KEYS, MAIN_ROOMS,
    TECHNIQUES, CampaignGame,
)
from tidelight.story import CHART_ROWS, ORIGINAL_ROOMS
from tidelight.view import View
from tidelight.world import TICK_HZ
from tools.campaign_routes import ECHO_ROUTES, FRAGMENT_ROUTES, LOG_ROUTES, ROUTES, SECRET_ROUTES, Route
from tools.connector_routes import BRANCH_CONTINUATIONS
from tools.demo import held_frames


Keys = frozenset[str]
VIDEO_FPS = 30
_DRILL_MOVES = (frozenset({"hyper_dash"}), frozenset({"wave_dash"}), frozenset({"wall_bounce"}), TECHNIQUES)


def tap(action: str) -> Iterator[Keys]:
    yield frozenset()
    yield frozenset({action})


def cross_passage(game: CampaignGame) -> Iterator[Keys]:
    while game.mode == "passage":
        yield frozenset()


def read_pages(game: CampaignGame) -> Iterator[Keys]:
    yield from cross_passage(game)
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
        if game.mode == "archive_complete":
            yield held | {"start"}
    assert game.run_deaths == losses, f"Failed attempt in {game.room.id}"
    assert game.mode != "play", f"Input route stopped inside {game.room.id}"
    return events


def walkthrough(game: CampaignGame, *, extras: bool = True, tour: bool = False,
                before_beacon: bool = False) -> Iterator[Keys]:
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
        route = ROUTES[room.id]
        if tour and room.id == "intake":
            yield from demonstrate_respawn(game)
        if extras and room.branch:
            yield from follow(game, SECRET_ROUTES[room.id])
            yield from cross_passage(game)
            assert game.room.id == room.branch and game.is_unlocked(room.branch)
            yield from read_pages(game)
            heard = yield from follow(game, ECHO_ROUTES.get(room.branch, ROUTES[room.branch]))
            if room.branch in ECHO_ROUTES:
                assert "echo" in heard, "The hidden hydrophone did not respond"
            assert game.mode == "room_clear" and room.branch in game.progress.cleared
            yield from tap("start")
            yield from cross_passage(game)
            assert game.room.id == room.id and game.world.elapsed_ticks > 0
            route = BRANCH_CONTINUATIONS[room.id]

        yield from follow(game, route)
        assert room.id in game.progress.cleared
        if (tour or before_beacon) and room.id == "spire":
            assert game.mode == "passage"
            yield from cross_passage(game)
            return
        if room != MAIN_ROOMS[-1]:
            assert game.mode == "passage"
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
        assert game.mode == "room_clear"
        assert game.progress.cleared == {room.id for room in ORIGINAL_ROOMS if not room.advanced}


def pressure_course(game: CampaignGame) -> Iterator[Keys]:
    from tools.advanced_routes import ADVANCED_ROUTES

    assert game.is_unlocked(ADVANCED_ROOMS[0].id)
    if game.mode == "play":
        yield from tap("back")
    yield from tap("select")
    assert game.mode == "select"
    for _ in CHART_ROWS:
        if game.rooms[game.selection] in ADVANCED_ROOMS:
            break
        yield from tap("down")
    assert game.rooms[game.selection] in ADVANCED_ROOMS
    for _ in ADVANCED_ROOMS:
        if game.rooms[game.selection] == ADVANCED_ROOMS[0]:
            break
        yield from tap("left")
    assert game.rooms[game.selection] == ADVANCED_ROOMS[0]

    for room, required in zip(ADVANCED_ROOMS, _DRILL_MOVES, strict=True):
        yield from tap("start")
        yield from cross_passage(game)
        assert game.room == room
        yield from read_pages(game)
        events = yield from follow(game, ADVANCED_ROUTES[room.id])
        assert required <= events, (room.id, required - events)
        assert game.mode == "room_clear" and room.id in game.progress.cleared


def pressure_preview(game: CampaignGame) -> Iterator[Keys]:
    for room in MAIN_ROOMS:
        game.progress.cleared.add(room.id)
        if room.id == COURSE_ENTRY:
            break
    game.progress.current = COURSE_ENTRY
    yield from tap("start")
    yield from follow(game, SECRET_ROUTES[COURSE_ENTRY])
    yield from read_pages(game)
    yield from follow(game, ECHO_ROUTES.get(game.room.id, ROUTES[game.room.id]))
    yield from pressure_course(game)


def chart_dive(game: CampaignGame, target: str) -> Iterator[Keys]:
    """Select a room using the chart, including shorter rows and wrapped edges."""
    if game.mode == "play":
        yield from tap("back")
    if game.mode != "select":
        yield from tap("select")
    assert game.mode == "select" and game.is_unlocked(target), (game.mode, target)
    positions = {room.id: (row, column) for row, rooms in enumerate(CHART_ROWS) for column, room in enumerate(rooms)}
    target_row, target_col = positions[target]
    row, _ = positions[game.rooms[game.selection].id]
    down = (target_row - row) % len(CHART_ROWS)
    up = (row - target_row) % len(CHART_ROWS)
    for _ in range(min(down, up)):
        yield from tap("down" if down <= up else "up")
    _, col = positions[game.rooms[game.selection].id]
    for _ in range(abs(col - target_col)):
        yield from tap("right" if col < target_col else "left")
    assert game.rooms[game.selection].id == target
    yield from tap("start")
    yield from read_pages(game)
    assert game.room.id == target and game.mode == "play"


def expedition(game: CampaignGame) -> Iterator[Keys]:
    """Recover every artifact and clear the new chain from an earned campaign save."""
    from tools.deep_routes import DEEP_PICKUP_ROUTES, DEEP_ROUTES, DEEP_SECRET_ROUTES

    for stage in ORIGINAL_ROOMS:
        if stage.id in FRAGMENT_ROOMS and stage.id not in game.progress.fragments:
            yield from chart_dive(game, stage.id)
            yield from follow(game, FRAGMENT_ROUTES[stage.id])
            yield from read_pages(game)
    entered_secrets = set()

    def find_channel(parent: str) -> Iterator[Keys]:
        channel = next(room.branch for room in game.rooms if room.id == parent)
        yield from chart_dive(game, parent)
        yield from follow(game, DEEP_SECRET_ROUTES[parent])
        yield from cross_passage(game)
        assert game.room.id == channel and channel in game.progress.secrets
        yield from read_pages(game)
        yield from follow(game, DEEP_PICKUP_ROUTES.get(channel, DEEP_ROUTES[channel]))
        assert game.mode == "room_clear" and channel in game.progress.cleared
        entered_secrets.add(channel)

    yield from find_channel("hyper-lock")
    for room in EXPEDITION_ROOMS:
        if room.id in DEEP_SECRET_ROUTES:
            yield from find_channel(room.id)
        yield from chart_dive(game, room.id)
        events = yield from follow(game, DEEP_PICKUP_ROUTES.get(room.id, DEEP_ROUTES[room.id]))
        assert game.world.required_techniques <= events, (room.id, game.world.required_techniques - events)
        assert game.mode == "room_clear" and room.id in game.progress.cleared
    assert entered_secrets == {"dry-dock", "blind-pocket"}
    assert game.collection_complete and len(game.progress.cleared) == len(game.rooms)


def expedition_preview(game: CampaignGame) -> Iterator[Keys]:
    from tools.deep_routes import DEEP_PICKUP_ROUTES, DEEP_ROUTES

    # Start from an isolated mid-campaign state for a short, spoiler-light reel.
    showcase = ("lip-work", "still-wall", "keel-arc", "hadal-engine", "abyss-crown")
    game.progress.cleared.update(room.id for room in game.rooms if room.id != "hadal-engine")
    game.progress.fragments.update(FRAGMENT_ROOMS)
    game.progress.collectibles.update(key for key in ARCHIVE_ITEMS if key.split(":")[0] not in showcase)
    for room_id in showcase:
        yield from chart_dive(game, room_id)
        yield from follow(game, DEEP_PICKUP_ROUTES.get(room_id, DEEP_ROUTES[room_id]))
    assert game.collection_complete


def refit_preview(game: CampaignGame) -> Iterator[Keys]:
    """Show representative routes from the chart without revealing the hidden entrances."""
    from tools.deep_routes import DEEP_ROUTES, FLOOD_UPPER_ROUTE

    showcase = ("service", "turbine", "breakwater", "spire", "shear-garden", "flood-knot", "hadal-engine")
    game.progress.cleared.update(room.id for room in game.rooms if room.id not in showcase)
    game.progress.collectibles.update(HADAL_KEYS)
    for room_id in showcase:
        if game.room.id != room_id or game.mode != "play":
            yield from chart_dive(game, room_id)
        route = FLOOD_UPPER_ROUTE if room_id == "flood-knot" else DEEP_ROUTES.get(room_id, ROUTES.get(room_id))
        assert route is not None
        yield from follow(game, route)
        yield from read_pages(game)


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


def replay(game: CampaignGame, actions: Iterator[Keys]) -> Iterator[None]:
    previous: Keys = frozenset()
    for held in actions:
        game.step(held, held - previous)
        previous = held
        yield


def perform(game: CampaignGame, *, extras: bool = True, tour: bool = False) -> Iterator[None]:
    return replay(game, walkthrough(game, extras=extras, tour=tour))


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
    for _ in replay(game, pressure_course(game)):
        pass
    print(f"Pressure course completed: {report(game)}")
    for _ in replay(game, expedition(game)):
        pass
    print(f"Deep archive complete ({game.collection_count}/{game.collection_total}): {report(game)}")


def verify_window() -> None:
    key_codes = {action: key for key, action in reversed(app.KEY_ACTION.items())}

    def route(game: CampaignGame) -> Iterator[frozenset[int]]:
        for held in walkthrough(game):
            yield frozenset(key_codes[action] for action in held)
        for held in pressure_course(game):
            yield frozenset(key_codes[action] for action in held)
        for held in expedition(game):
            yield frozenset(key_codes[action] for action in held)

    with TemporaryDirectory(prefix="tidelight-check-") as directory:
        path = Path(directory) / "progress.json"
        game = exercise_window(path, route)
        print(report(game))
        resumed = CampaignGame(game.save)
        assert resumed.progress.cleared == game.progress.cleared
        assert resumed.progress.hidden_ending and resumed.is_unlocked("overpressure")
        assert all(room.id in resumed.progress.best for room in ADVANCED_ROOMS)
        assert resumed.collection_complete
        assert all(room.id in resumed.progress.best for room in EXPEDITION_ROOMS)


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
        assert game.mode == "passage"
        yield from physical_tap(pygame.K_ESCAPE)
        assert game.mode == "pause" and game.passage is not None
        yield from physical_tap(pygame.K_ESCAPE)
        for _ in cross_passage(game):
            yield frozenset()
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
        print("Remap, conflict, cancel, live jump, paused passage, death, reload and defaults verified")


def soundtrack(
    path: Path, total_frames: int, chapters: list[tuple[int, int]], cues: list[tuple[int, str]],
    *, fps: int = VIDEO_FPS,
) -> None:
    tracks = {chapter: score_samples(chapter) for chapter in {chapter for _, chapter in chapters}}
    mix = array("h")
    boundaries = chapters[1:] + [(total_frames, 0)]
    for (begin, chapter), (end, _) in zip(chapters, boundaries):
        samples = tracks[chapter]
        length = round(end * RATE / fps) - round(begin * RATE / fps)
        for index in range(length):
            fade = min(1.0, index / 3000, (length - index) / 3000)
            mix.append(round(samples[index % len(samples)] * SCORE_GAIN * fade))

    effects = {event: effect_samples(EFFECTS[event]) for _, event in cues if event in EFFECTS}
    for frame, event in cues:
        if event in effects:
            start = round(frame * RATE / fps)
            for offset, value in enumerate(effects[event][:len(mix) - start]):
                index = start + offset
                mix[index] = max(-32768, min(32767, mix[index] + round(value * EFFECTS[event].volume)))
    if sys.byteorder != "little":
        mix.byteswap()
    with wave.open(str(path), "wb") as stream:
        stream.setparams((1, 2, RATE, len(mix), "NONE", "not compressed"))
        stream.writeframes(mix.tobytes())


def record(output: Path, *, tour: bool = False, advanced: bool = False, deep: bool = False,
           connections: bool = False, refit: bool = False) -> None:
    encoder = shutil.which("ffmpeg")
    if encoder is None:
        raise RuntimeError("FFmpeg with libx264 is required to record a preview")
    if output.suffix.lower() != ".mp4" or output.exists() or output.is_symlink():
        raise ValueError("Recording needs a new .mp4 output path")

    game = CampaignGame()
    view = View()
    cue_tracker = CueTracker()
    fps = TICK_HZ if advanced or deep or connections or refit else VIDEO_FPS
    frame_step = TICK_HZ // fps
    scale_duration = fps // VIDEO_FPS
    with TemporaryDirectory(prefix=".tidelight-preview-", dir=output.parent) as directory:
        staged = Path(directory) / "campaign.mp4"
        command = [
            encoder, "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pixel_format", "rgb24",
            "-video_size", "320x180", "-framerate", str(fps), "-i", "pipe:0", "-an", "-vf",
            "scale=1280:720:flags=neighbor", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(staged),
        ]
        with subprocess.Popen(command, stdin=subprocess.PIPE) as process:
            assert process.stdin is not None
            try:
                frame_index = 105 * scale_duration
                for _ in range(frame_index):
                    process.stdin.write(pygame.image.tobytes(view.draw(game), "RGB"))
                    game.ticks += frame_step

                last_panel = None
                chapters = [(0, game.room.chapter)]
                cues = []
                if refit:
                    frames_played = replay(game, refit_preview(game))
                elif deep:
                    frames_played = replay(game, expedition_preview(game))
                elif advanced:
                    frames_played = replay(game, pressure_preview(game))
                elif connections:
                    frames_played = replay(game, walkthrough(game, extras=False, before_beacon=True))
                else:
                    frames_played = perform(game, extras=not tour, tour=tour)
                for tick, _ in enumerate(frames_played, start=1):
                    chapter = ambience_chapter(game)
                    if chapters[-1][1] != chapter:
                        chapters.append((frame_index, chapter))
                    cues.extend((frame_index, event) for event in cue_tracker.events(game))
                    settings_state = (game.settings_capture, game.key_label("jump")) if game.mode == "settings" else ()
                    panel = game.mode, game.room.id, game.story_index, settings_state
                    frames = int(tick % frame_step == 0)
                    if panel != last_panel:
                        frames += {"log": 72, "room_clear": 39, "win": 90, "settings": 105,
                                   "archive_complete": 144, "select": 90 if tour or advanced else 20}.get(
                            game.mode, 0
                        ) * scale_duration
                    last_panel = panel
                    if frames:
                        process.stdin.write(pygame.image.tobytes(view.draw(game), "RGB"))
                        # Extend reading time without changing the room or input replay.
                        for _ in range(frames - 1):
                            game.ticks += frame_step
                            game.transition_ticks = max(0, game.transition_ticks - frame_step)
                            process.stdin.write(pygame.image.tobytes(view.draw(game), "RGB"))
                        frame_index += frames
                final_frames = (90 if tour else 30) * scale_duration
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
        soundtrack(score, frame_index, chapters, cues, fps=fps)
        subprocess.run([
            encoder, "-hide_banner", "-loglevel", "error", "-i", str(staged), "-i", str(score),
            "-c:v", "copy", "-af", "volume=3dB", "-c:a", "aac", "-b:a", "96k",
            "-movflags", "+faststart", str(final),
        ], check=True)
        # Link only after a complete encode, with no implicit replacement.
        output.hardlink_to(final)
    if refit:
        print(f"Refit showcase recorded with {game.run_ticks} gameplay ticks and {game.run_deaths} losses")
    else:
        print(report(game))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="check the normal, hidden and pressure course routes")
    commands.add_parser("window", help="run the hidden and pressure course routes in a native window")
    commands.add_parser("controls-window", help="verify remapping and respawn through two native launches")
    preview = commands.add_parser("record", help="capture a campaign preview from the game renderer")
    preview.add_argument("output", type=Path)
    subject = preview.add_mutually_exclusive_group()
    subject.add_argument("--tour", action="store_true", help="show the main route and stop before the finale")
    subject.add_argument("--advanced", action="store_true", help="show a hidden relay and all four drills")
    subject.add_argument("--deep", action="store_true", help="show the new techniques, top trials and archive reward")
    subject.add_argument("--connections", action="store_true", help="show the connected chapters before the finale")
    subject.add_argument("--refit", action="store_true", help="show the rebuilt main and expert routes")
    args = parser.parse_args()
    if args.command == "check":
        check()
    elif args.command == "window":
        verify_window()
    elif args.command == "controls-window":
        verify_controls_window()
    else:
        record(args.output, tour=args.tour, advanced=args.advanced, deep=args.deep,
               connections=args.connections, refit=args.refit)


if __name__ == "__main__":
    main()
