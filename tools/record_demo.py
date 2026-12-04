"""Record the annotated TideLight walkthrough using the game's own renderer."""

import argparse
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import islice
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from typing import BinaryIO

import pygame

from tidelight import app, view
from tidelight.world import TICK_HZ
from tools.demo import ROUTE, check_route, run_replay


FPS = 30
VIDEO_WIDTH, VIDEO_HEIGHT = 1280, 720
GAME_WIDTH, GAME_HEIGHT = view.WIDTH * 3, view.HEIGHT * 3
GAME_X, GAME_Y = 28, 80

BACKGROUND = (4, 15, 25)
PANEL = (9, 26, 39)
BORDER = (36, 67, 81)
PRIMARY = (229, 246, 237)
SECONDARY = (157, 191, 200)
ACCENT = (123, 247, 199)
KEYS = (
    ("left", "LEFT"), ("right", "RIGHT"), ("up", "UP"), ("down", "DOWN"),
    ("jump", "Z"), ("dash", "X"), ("grab", "C"), ("restart", "R"),
    ("debug", "F1"), ("start", "ENTER"), ("back", "ESC"),
)
CHAPTERS = ("Deploy", "Retry", "Boost", "Rebound", "Ascend", "Inspect", "Full run")


@dataclass(frozen=True, slots=True)
class Caption:
    chapter: int
    headline: str
    body: str
    detail: str = ""


class Recorder:
    def __init__(self, stream: BinaryIO) -> None:
        self.stream = stream
        self.game = app.Game(app.load_world())
        self.view = view.View()
        self.canvas = pygame.Surface((VIDEO_WIDTH, VIDEO_HEIGHT))
        self.scaled = pygame.Surface((GAME_WIDTH, GAME_HEIGHT), depth=self.view.canvas)
        self.title = pygame.font.Font(None, 38)
        self.heading = pygame.font.Font(None, 34)
        self.regular = pygame.font.Font(None, 26)
        self.small = pygame.font.Font(None, 21)
        self.font_cache: dict[tuple[pygame.font.Font, str, tuple[int, int, int]], pygame.Surface] = {}
        self.held: frozenset[str] = frozenset()
        self.frames = 0
        self.last_caption: Caption | None = None
        self.base = pygame.Surface(self.canvas.get_size())

    def _text(self, target: pygame.Surface, text: str, point: tuple[int, int],
              font: pygame.font.Font, color: tuple[int, int, int] = PRIMARY) -> None:
        key = font, text, color
        if key not in self.font_cache:
            self.font_cache[key] = font.render(text, True, color)
        target.blit(self.font_cache[key], point)

    def _paragraph(self, text: str, x: int, y: int, font: pygame.font.Font,
                   color: tuple[int, int, int], width: int = 204) -> int:
        line = ""
        for word in text.split():
            candidate = f"{line} {word}" if line else word
            if line and font.size(candidate)[0] > width:
                self._text(self.base, line, (x, y), font, color)
                y += font.get_linesize() + 3
                line = word
            else:
                line = candidate
        if line:
            self._text(self.base, line, (x, y), font, color)
            y += font.get_linesize() + 3
        return y

    def _set_caption(self, caption: Caption) -> None:
        self.last_caption = caption
        self.base.fill(BACKGROUND)
        self._text(self.base, "TIDELIGHT", (28, 18), self.title)
        self._text(self.base, "CLASSROOM WALKTHROUGH", (229, 27), self.small, SECONDARY)
        self._text(self.base, "SCRIPTED GAMEPLAY", (1065, 27), self.small, ACCENT)
        pygame.draw.rect(self.base, BORDER, (27, 79, GAME_WIDTH + 2, GAME_HEIGHT + 2), 1)

        pygame.draw.rect(self.base, PANEL, (1012, 80, 240, 540))
        pygame.draw.rect(self.base, BORDER, (1012, 80, 240, 540), 1)
        pygame.draw.rect(self.base, ACCENT, (1012, 80, 52, 3))
        self._text(self.base, CHAPTERS[caption.chapter].upper(), (1030, 106), self.small, ACCENT)
        y = self._paragraph(caption.headline, 1030, 140, self.heading, PRIMARY)
        y = self._paragraph(caption.body, 1030, y + 16, self.regular, PRIMARY)
        if caption.detail:
            pygame.draw.line(self.base, BORDER, (1030, y + 17), (1234, y + 17))
            self._paragraph(caption.detail, 1030, y + 35, self.small, SECONDARY)

        self._text(self.base, "HELD INPUT", (28, 650), self.small, SECONDARY)
        for index, title in enumerate(CHAPTERS):
            x = 28 + 175 * index
            color = ACCENT if index == caption.chapter else BORDER
            pygame.draw.rect(self.base, color, (x, 683, 165, 2))
            self._text(self.base, title, (x, 691), self.small, color if index == caption.chapter else SECONDARY)

    def _frame(self, caption: Caption, playback: str, duplicates: int = 1) -> None:
        if self.last_caption != caption:
            self._set_caption(caption)
        rendered = self.view.draw(self.game)
        pygame.transform.scale(rendered, self.scaled.get_size(), self.scaled)
        self.canvas.blit(self.base, (0, 0))
        self.canvas.blit(self.scaled, (GAME_X, GAME_Y))
        self._text(self.canvas, playback, (1030, 589), self.small, SECONDARY)

        x = 133
        for action, key in KEYS:
            on = action in self.held
            width = self.small.size(key)[0] + 22
            box = x, 644, width, 25
            pygame.draw.rect(self.canvas, ACCENT if on else PANEL, box, border_radius=3)
            if not on:
                pygame.draw.rect(self.canvas, BORDER, box, 1, border_radius=3)
            self._text(self.canvas, key, (x + 11, 650), self.small, BACKGROUND if on else SECONDARY)
            x += width + 7

        data = pygame.image.tobytes(self.canvas, "RGB")
        for _ in range(duplicates):
            self.stream.write(data)
        self.frames += duplicates

    def pause(self, seconds: int, caption: Caption) -> None:
        state = "VIEW PAUSED" if self.game.mode == "play" else "GAME SCREEN"
        for _ in range(seconds * FPS):
            # Only the room's ambient animation advances between action clips.
            self.game.ticks += TICK_HZ // FPS
            self._frame(caption, state)

    def key(self, action: str) -> None:
        self.held = frozenset((action,))
        self.game.step(self.held, self.held)

    def clip(self, replay: Iterator[frozenset[str]], ticks: int,
             caption: Caption, frames_per_tick: int) -> None:
        for held in islice(replay, ticks):
            self.held = held
            self._frame(caption, f"1/{frames_per_tick * 2} SPEED", frames_per_tick)

    def require_victory(self) -> None:
        if self.game.mode != "win" or self.game.world.deaths:
            raise RuntimeError("Recorded route failed to reach the beacon with zero losses")

    def walkthrough(self) -> None:
        self.pause(5, Caption(0, "Wake the beacon", "Pilot a dive drone across a submerged relay station.",
                              "The demonstration uses a repeatable sequence of game inputs."))
        self.pause(7, Caption(0, "Read the controls", "Use arrows or WASD to move. Jump with Z or Space.",
                              "X boosts in the chosen direction. C or Shift grabs a wall."))
        self.key("start")
        self.pause(5, Caption(0, "Deploy the drone", "Press Enter to begin the timed run.",
                              "The HUD tracks the elapsed time, losses, dash charge and grip."))

        self.failed_attempt()
        replay = run_replay(self.game, ROUTE)
        self.show_gap(replay)
        self.show_rebound(replay)
        self.show_climb(replay)
        self.require_victory()
        self.pause(7, Caption(4, "Beacon online", "Touch the beacon to end the attempt and freeze the timer.",
                              "The result screen offers replay and return to the title."))

        self.inspect()
        self.full_run()

    def failed_attempt(self) -> None:
        self.held = frozenset()
        self.pause(5, Caption(1, "Spot the pit", "The first deck breaks at the orange teeth.",
                              "Try moving straight ahead to see the station's immediate retry."))
        caption = Caption(1, "Fall and recover", "Walking off the edge drops the drone into the hazard.",
                          "Watch the loss counter change as the drone returns to its launch point.")
        for index, held in enumerate(run_replay(self.game, ((85, "right"),))):
            self.held = held
            pace = 3 if index < 30 else 9
            self._frame(caption, f"1/{2 * pace} SPEED", pace)
            if self.game.world.deaths:
                break
        if self.game.world.deaths != 1:
            raise RuntimeError("The hazard demonstration did not produce exactly one loss")
        self.held = frozenset()
        self.clip(run_replay(self.game, ((18, ""),)), 18,
                  Caption(1, "Back at launch", "The drone returns with a fresh boost and full grip.",
                          "The timer and accumulated losses stay with this attempt."), 4)
        self.key("restart")
        if self.game.world.deaths or self.game.world.elapsed_ticks:
            raise RuntimeError("The restart demonstration did not clear the attempt")
        self.pause(5, Caption(1, "Reset with R", "R starts a fresh attempt from the same launch point.",
                              "Time and losses both return to zero."))

    def show_gap(self, replay: Iterator[frozenset[str]]) -> None:
        self.pause(5, Caption(2, "Plan the boost", "Gather speed, hold jump at the edge, then boost right.",
                              "The pale diamond in the HUD shows an available boost."))
        self.clip(replay, 27, Caption(2, "Run up to the edge", "Hold Right across the launch deck.",
                                      "The input row lights up the keys used for the current action."), 5)
        self.clip(replay, 7, Caption(2, "Hold the jump", "Hold Z while moving right to gain height.",
                                     "Releasing jump early cuts the rise."), 15)
        self.pause(4, Caption(2, "Aim right", "With Right held, press X once to boost horizontally.",
                              "Diagonal input also works and keeps the boost's total speed constant."))
        self.clip(replay, 10, Caption(2, "Cross the gap", "The drone pauses briefly, then boosts past the hazard.",
                                      "A mint streak shows the boost as the HUD marks the charge spent."), 22)
        self.clip(replay, 26, Caption(2, "Land and recharge", "Keep Right held to reach the lower deck.",
                                      "Landing brings back the boost once the cooldown has ended."), 6)

    def show_rebound(self, replay: Iterator[frozenset[str]]) -> None:
        self.pause(5, Caption(3, "Use the partition", "The high lip is easiest to reach by pushing off the wall.",
                              "Jump toward the wall, release Z, then press Z again while against it."))
        self.clip(replay, 27, Caption(3, "Jump into the wall", "Hold Right through the jump and release Z after contact.",
                                      "Press into the wall to control the downward slide."), 6)
        self.pause(4, Caption(3, "Rebound left", "With the drone at the wall, tap Z again and steer left.",
                              "The wall jump initially sends the drone away from the partition."))
        self.clip(replay, 12, Caption(3, "Push off", "The jump sends the drone upward and to the left.",
                                      "Release Left as you approach the shelf."), 14)
        self.clip(replay, 18, Caption(3, "Land on the shelf", "Keep the jump held while the drone settles on the shelf.",
                                      "The shelf is your launch point for the next jump."), 8)
        self.clip(replay, 47, Caption(3, "Reach the upper deck", "Step to the shelf's edge and jump back to the right.",
                                      "Ease off Right over the partition to land on top."), 5)

    def show_climb(self, replay: Iterator[frozenset[str]]) -> None:
        self.pause(5, Caption(4, "Prepare the grab", "The last shaft climbs to the relay deck.",
                              "Jump toward the far wall and hold C to catch it."))
        self.clip(replay, 25, Caption(4, "Catch the far wall", "Jump right across the narrow drop while holding C.",
                                      "Grip begins to drain when the drone is attached."), 7)
        self.pause(4, Caption(4, "Find the lip", "Keep holding C and press Up to climb toward the light rim.",
                              "The grip meter shows how long the drone can remain on the wall."))
        self.clip(replay, 36, Caption(4, "Climb and step on", "Hold Up, Right and C until the drone clears the lip.",
                                      "Grip fills when you step onto the deck."), 9)
        self.clip(replay, 19, Caption(4, "Reach the beacon", "Walk right across the relay deck to the pulsing beacon."), 8)

    def inspect(self) -> None:
        self.key("restart")
        self.key("debug")
        if not self.game.debug:
            raise RuntimeError("F1 did not enable the debug overlay")
        self.pause(6, Caption(5, "Inspect the motion", "F1 shows the drone's collision box, state and velocities.",
                              "The overlay also lists input grace, boost travel, hitstop and cooldown."))
        replay = run_replay(self.game, ROUTE)
        self.clip(replay, 34, Caption(5, "Watch the launch", "The run speed settles before jumping. Negative vy means the drone is rising.",
                                      "The small orange box follows the collision body."), 4)
        self.clip(replay, 2, Caption(5, "Read hitstop", "The game holds position for two simulation ticks at boost activation.",
                                     "Freeze counts down while the drone is still."), 36)
        self.clip(replay, 8, Caption(5, "Read travel", "Eight travel ticks carry a horizontal boost 40 game pixels.",
                                     "The diagnostic line shows the travel timer counting down."), 23)
        self.clip(replay, 26, Caption(5, "Read the recovery", "The drone slides out of boost with horizontal momentum.",
                                      "Cooldown counts down while the drone returns to normal movement."), 5)
        self.key("restart")
        self.pause(4, Caption(5, "Compare jump heights", "From the same launch point, try a quick tap and a longer hold.",
                              "The input row shows exactly when Z stays held."))
        self.clip(run_replay(self.game, ((1, "jump"), (31, ""))), 32,
                  Caption(5, "Tap Z", "A quick release produces a low arc.",
                          "The debug velocity turns positive soon after the tap."), 6)
        self.clip(run_replay(self.game, ((18, "jump"), (20, ""))), 38,
                  Caption(5, "Hold Z", "Holding through lift-off reaches visibly higher from the same spot.",
                          "Use the larger arc to cross the first gap."), 6)

    def full_run(self) -> None:
        self.key("debug")
        self.key("restart")
        self.pause(5, Caption(6, "One continuous run", "The full run follows at normal speed with the debug box hidden.",
                              "Watch for the boost, rebound and final grab in order."))
        caption = Caption(6, "Restore the beacon", "Boost across the gap, rebound onto the shelf and climb to the beacon.")
        for index, held in enumerate(run_replay(self.game, ROUTE), start=1):
            self.held = held
            if index % (TICK_HZ // FPS) == 0:
                self._frame(caption, "REAL TIME")
        self.require_victory()
        self.held = frozenset()
        run_time = self.game.world.elapsed_ticks / TICK_HZ
        self.pause(8, Caption(6, "Run complete", f"The scripted drone restores the beacon in {run_time:.2f} seconds with zero losses.",
                              "Press R to try again or Esc to return to the title."))
        self.key("back")
        self.pause(5, Caption(6, "Play TideLight", "In the project environment, run python -m tidelight.",
                              "Enter deploys the drone. F1 reveals the movement diagnostics."))


def record(output: Path, overwrite: bool) -> float:
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise RuntimeError("ffmpeg with libx264 is required to record the walkthrough")
    if output.suffix.lower() != ".mp4":
        raise ValueError("The output filename must end in .mp4")
    if (output.exists() or output.is_symlink()) and not overwrite:
        raise FileExistsError(f"Output already exists. Pass --overwrite to replace {output}")

    check_route()
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    pygame.display.init()
    try:
        with TemporaryDirectory(prefix=".tidelight-record-", dir=output.parent) as directory:
            staged = Path(directory) / "walkthrough.mp4"
            command = [
                ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin",
                "-f", "rawvideo", "-pixel_format", "rgb24",
                "-video_size", f"{VIDEO_WIDTH}x{VIDEO_HEIGHT}", "-framerate", str(FPS), "-i", "pipe:0",
                "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-threads", "4",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(staged),
            ]
            with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
                assert encoder.stdin is not None
                try:
                    recorder = Recorder(encoder.stdin)
                    recorder.walkthrough()
                    encoder.stdin.close()
                except BaseException:
                    encoder.kill()
                    raise
                if encoder.wait() != 0:
                    raise RuntimeError("ffmpeg failed to encode the walkthrough")

            seconds = recorder.frames / FPS
            if not 180 <= seconds <= 300:
                raise RuntimeError(f"Walkthrough duration is outside 3–5 minutes: {seconds:.2f}s")
            if overwrite:
                staged.replace(output)
            else:
                os.link(staged, output)
            return seconds
    finally:
        pygame.quit()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="path of the MP4 to write")
    parser.add_argument("--overwrite", action="store_true", help="replace an existing MP4")
    args = parser.parse_args()
    output = args.output.expanduser().absolute()
    try:
        duration = record(output, args.overwrite)
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"Recording failed: {error}\n")
    print(f"Recorded {output} ({duration:.2f}s, {VIDEO_WIDTH}x{VIDEO_HEIGHT}, {FPS} fps)")


if __name__ == "__main__":
    main()
