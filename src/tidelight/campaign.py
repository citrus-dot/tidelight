"""Room progression, story flow, and local campaign progress."""

from collections import deque
from collections.abc import Collection, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from importlib.resources import files
from itertools import pairwise
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
from typing import TYPE_CHECKING

if sys.platform == "win32":
    import msvcrt
else:
    import fcntl

from .bindings import ACTION_LABELS, CANCEL_KEY, binding_error, decode_bindings, key_name, keys_for
from .passage_layout import PassageLink, passage_link
from .story import CHAPTERS, CHART_ROWS, ENDING, HIDDEN_ENDING, ORIGINAL_ROOMS, PASSAGE_DIALOGUE, ROOMS, Dialogue, RoomSpec
from .world import DeathPose, World

if TYPE_CHECKING:
    from .world import FeedbackCue


MAIN_ROOMS = tuple(room for room in ROOMS if not room.optional)
ADVANCED_ROOMS = tuple(room for room in ORIGINAL_ROOMS if room.advanced)
EXPEDITION_ROOMS = tuple(room for room in ROOMS if room.advanced and room.track != "pressure")
_TRAINING_AND_TRIALS = (*ADVANCED_ROOMS, *EXPEDITION_ROOMS)
_TECHNIQUE_NAMES = {
    "hyper_dash": "hyper", "wave_dash": "wave", "wall_bounce": "wall bounce",
    "coyote_jump": "coyote", "neutral_jump": "neutral", "super_dash": "super", "charge_launch": "charge",
}
TECHNIQUES = frozenset(("hyper_dash", "wave_dash", "wall_bounce"))
COURSE_ENTRY = "service"
COURSE_FINAL = "surge-lock"
_COURSE_NEXT = {room.id: next_room for room, next_room in pairwise(_TRAINING_AND_TRIALS)}
_COURSE_PATH = (COURSE_ENTRY, *(room.id for room in _TRAINING_AND_TRIALS))
_COURSE_REQUIREMENTS = {room_id: previous_id for previous_id, room_id in pairwise(_COURSE_PATH)}
_REQUIRED_MOVES = {
    COURSE_FINAL: TECHNIQUES,
    "lip-work": frozenset({"coyote_jump"}),
    "still-wall": frozenset({"neutral_jump"}),
    "keel-arc": frozenset({"super_dash", "charge_launch"}),
    "shear-garden": frozenset({"wave_dash", "wall_bounce"}),
    "abyss-crown": frozenset({"coyote_jump", "charge_launch", "wall_bounce"}),
    "hadal-engine": frozenset({"super_dash", "wave_dash", "wall_bounce"}),
}
ROOM_BY_ID = {room.id: room for room in ROOMS}
ROOM_INDEX = {room.id: index for index, room in enumerate(ROOMS)}
_CHART_POSITIONS = {room.id: (row, column) for row, rooms in enumerate(CHART_ROWS)
                    for column, room in enumerate(rooms)}
HIDDEN_RELAYS = frozenset(room.branch for room in ROOMS if room.branch)
_STORY_RELAYS = frozenset(room.branch for room in MAIN_ROOMS if room.branch)
FRAGMENT_ROOMS = frozenset(room.id for room in ORIGINAL_ROOMS if not room.advanced)
ARCHIVE_ITEMS = {f"{room.id}:{item.kind}": item for room in ROOMS for item in room.items}
HADAL_KEYS = frozenset(("dry-dock:core", "blind-pocket:core"))
_KEYED_TRIALS = frozenset(("abyss-crown", "hadal-engine"))
TRIAL_FRAGMENTS = 8
SAVE_VERSION = 2


class UnsupportedSaveVersion(ValueError):
    """The save file predates the current schema and must be rebuilt."""

    def __init__(self, version: object) -> None:
        super().__init__(f"Unsupported save version {version!r}")
        self.version = version
TRANSITION_DURATIONS = {"room": 14, "resume": 8, "menu": 9, "continuous": 0}
RESUME_ACTIONS = frozenset(("jump", "dash", "left", "right", "up", "down"))
_SETTINGS_TOGGLES = {"assist": "Assist", "reduced_motion": "Reduced motion", "muted": "Sound"}
_SETTINGS_MENU = tuple((_SETTINGS_TOGGLES | ACTION_LABELS | {"defaults": "Restore defaults"}).items())


def chart_step(selection: int, horizontal: int = 0, vertical: int = 0) -> int:
    """Navigate from a room index across rows of different widths."""
    row, column = _CHART_POSITIONS[ROOMS[selection].id]
    if vertical:
        rooms = CHART_ROWS[(row + vertical) % len(CHART_ROWS)]
        return ROOM_INDEX[rooms[min(column, len(rooms) - 1)].id]

    rooms = CHART_ROWS[row]
    return ROOM_INDEX[rooms[(column + horizontal) % len(rooms)].id]


@dataclass(frozen=True, slots=True)
class VisualCue:
    tick: int
    room_id: str
    cue: "FeedbackCue"


@dataclass(slots=True)
class Passage:
    source_room: RoomSpec
    source_world: World
    target_room: RoomSpec
    target_world: World
    link: PassageLink
    duration: int
    briefing: bool = True
    dialogue: Dialogue = ()
    assisted: bool = False
    arrival_notice: str = ""
    elapsed: int = 0

    @property
    def progress(self) -> float:
        return self.elapsed / self.duration

    @property
    def chapter_lines(self) -> tuple[str, ...]:
        return tuple(line for _, line in self.dialogue)


@dataclass(frozen=True, slots=True)
class ReturnPoint:
    room: RoomSpec
    world: World
    assisted: bool


@dataclass(slots=True)
class Progress:
    current: str = "dock"
    cleared: set[str] = field(default_factory=set)
    fragments: set[str] = field(default_factory=set)
    collectibles: set[str] = field(default_factory=set)
    logs: set[str] = field(default_factory=set)
    secrets: set[str] = field(default_factory=set)
    briefings: set[str] = field(default_factory=set)
    best: dict[str, int] = field(default_factory=dict)
    hidden_ending: bool = False
    assist: bool = False
    reduced_motion: bool = False
    muted: bool = False
    bindings: dict[str, int] = field(default_factory=dict)

    @classmethod
    def decode(cls, data: object) -> "Progress":
        if not isinstance(data, dict) or type(data.get("version")) is not int:
            raise ValueError("Unsupported save format")
        if data["version"] != SAVE_VERSION:
            raise UnsupportedSaveVersion(data["version"])
        result = cls()
        current = data.get("current", result.current)
        if not isinstance(current, str):
            raise ValueError("Invalid room in save")
        if current in ROOM_BY_ID and not ROOM_BY_ID[current].optional:
            result.current = current

        for name in _DISCOVERIES:
            values = data.get(name, [])
            if not isinstance(values, list) or not all(isinstance(item, str) for item in values):
                raise ValueError(f"Invalid {name} in save")
            known = _DISCOVERY_KEYS.get(name, ROOM_BY_ID)
            setattr(result, name, set(values).intersection(known))

        best = data.get("best", {})
        if not isinstance(best, dict) or not all(type(ticks) is int and ticks > 0 for ticks in best.values()):
            raise ValueError("Invalid room times in save")
        result.best = {room: ticks for room, ticks in best.items() if room in ROOM_BY_ID}

        for name in ("hidden_ending", "assist", "reduced_motion", "muted"):
            value = data.get(name, False)
            if type(value) is not bool:
                raise ValueError(f"Invalid {name} in save")
            setattr(result, name, value)
        result.bindings = decode_bindings(data.get("bindings"))
        return result

    def encode(self) -> dict[str, object]:
        return {
            "version": SAVE_VERSION,
            "current": self.current,
            "cleared": sorted(self.cleared),
            "fragments": sorted(self.fragments),
            "collectibles": sorted(self.collectibles),
            "logs": sorted(self.logs),
            "secrets": sorted(self.secrets),
            "briefings": sorted(self.briefings),
            "best": dict(sorted(self.best.items())),
            "hidden_ending": self.hidden_ending,
            "assist": self.assist,
            "reduced_motion": self.reduced_motion,
            "muted": self.muted,
            "bindings": dict(sorted(self.bindings.items())),
        }


def default_save_path() -> Path:
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "TideLight" / "progress.json"
    data_home = os.environ.get("LOCALAPPDATA" if sys.platform == "win32" else "XDG_DATA_HOME")
    parent = Path(data_home) if data_home else Path.home() / ".local" / "share"
    return parent / "TideLight" / "progress.json"


_SAVE_SCALARS = ("current", "assist", "reduced_motion", "muted")
_DISCOVERIES = ("cleared", "fragments", "collectibles", "logs", "secrets", "briefings")
_DISCOVERY_KEYS = {"secrets": HIDDEN_RELAYS, "collectibles": ARCHIVE_ITEMS, "fragments": FRAGMENT_ROOMS}


def _saved_scalars(progress: Progress) -> dict[str, str | bool]:
    return {name: getattr(progress, name) for name in _SAVE_SCALARS}


def _merge_discoveries(target: Progress, source: Progress) -> None:
    for name in _DISCOVERIES:
        getattr(target, name).update(getattr(source, name))
    for room, ticks in source.best.items():
        target.best[room] = min(ticks, target.best.get(room, ticks))
    target.hidden_ending |= source.hidden_ending


@contextmanager
def _save_lock(path: Path) -> Iterator[None]:
    # Atomic replacement changes the save's inode. Lock a stable sibling file.
    lock_path = path.with_name(f".{path.name}.lock")
    with lock_path.open("a+b") as stream:
        descriptor = stream.fileno()
        if sys.platform == "win32":
            stream.seek(0)
            msvcrt.locking(descriptor, msvcrt.LK_LOCK, 1)
        else:
            fcntl.flock(descriptor, fcntl.LOCK_EX)
        try:
            yield
        finally:
            if sys.platform == "win32":
                stream.seek(0)
                msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)


class SaveFile:
    """Merge independent session progress and replace the save atomically."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.warning = ""
        self._read_failed = False
        self._baseline = _saved_scalars(Progress())
        self._binding_baseline: dict[str, int] = {}

    def _read_disk(self) -> Progress:
        try:
            return Progress.decode(json.loads(self.path.read_text(encoding="utf-8")))
        except FileNotFoundError:
            return Progress()

    def _archive_legacy(self, version: object) -> None:
        backup = self.path.with_name(f"{self.path.name}.v{version}.bak")
        self.path.replace(backup)

    def _read_latest(self) -> Progress:
        try:
            return self._read_disk()
        except UnsupportedSaveVersion as error:
            self._archive_legacy(error.version)
            return Progress()

    def _warn_unreadable(self) -> None:
        self._read_failed = True
        self.warning = "Cannot read save. Progress is session-only."

    def read(self) -> Progress:
        try:
            progress = self._read_latest()
        except (OSError, ValueError):
            self._warn_unreadable()
            return Progress()
        self._read_failed = False
        self.warning = ""
        self._baseline = _saved_scalars(progress)
        self._binding_baseline = dict(progress.bindings)
        return progress

    def write(self, progress: Progress) -> None:
        if self._read_failed:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with _save_lock(self.path):
                try:
                    latest = self._read_latest()
                except (OSError, ValueError):
                    self._warn_unreadable()
                    return

                desired = _saved_scalars(progress)
                for name, value in desired.items():
                    if value != self._baseline[name]:
                        setattr(latest, name, value)
                bindings = dict(latest.bindings)
                for action in ACTION_LABELS:
                    key = progress.bindings.get(action)
                    if key == self._binding_baseline.get(action):
                        continue
                    if key is None:
                        bindings.pop(action, None)
                    else:
                        bindings[action] = key
                binding_conflict = decode_bindings(bindings) != bindings
                if not binding_conflict:
                    latest.bindings = bindings
                _merge_discoveries(latest, progress)
                self._replace(latest)
                self._baseline = desired
                if binding_conflict:
                    progress.bindings = dict(latest.bindings)
                self._binding_baseline = dict(progress.bindings)
                _merge_discoveries(progress, latest)
            self.warning = "Key conflict. Kept saved bindings." if binding_conflict else ""
        except OSError:
            self.warning = "Cannot write save. Progress is session-only."

    def _replace(self, progress: Progress) -> None:
        staged = None
        try:
            with NamedTemporaryFile(
                dir=self.path.parent, prefix=".tidelight-", encoding="utf-8", mode="w", delete=False
            ) as stream:
                staged = Path(stream.name)
                json.dump(progress.encode(), stream, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            staged.replace(self.path)
        finally:
            if staged is not None:
                with suppress(OSError):
                    staged.unlink(missing_ok=True)


def load_room(room: RoomSpec | str) -> World:
    room = ROOM_BY_ID[room.id if isinstance(room, RoomSpec) else room]
    filename = f"campaign-{room.id}.txt"
    world = World.from_text(files("tidelight").joinpath("data", filename).read_text(encoding="utf-8"))
    world.required_techniques = _REQUIRED_MOVES.get(room.id, frozenset())
    return world


class CampaignGame:
    """Present a series of independent World attempts as one saved campaign."""

    rooms = ROOMS
    chapters = CHAPTERS
    death_duration = 34
    collection_total = len(FRAGMENT_ROOMS) + len(ARCHIVE_ITEMS)

    def __init__(self, save: SaveFile | None = None) -> None:
        self.save = save
        self.progress = save.read() if save is not None else Progress()
        self.room = MAIN_ROOMS[0]
        self.world = load_room(self.room)
        self.mode = "title"
        self.debug = False
        self.ticks = 0
        self.room_started = 0
        self.passage: Passage | None = None
        self.visual_cues: deque[VisualCue] = deque(maxlen=128)
        self.selection = ROOM_INDEX[self.resume_id]
        self.run_ticks = 0
        self.run_deaths = 0
        self.death_pose: DeathPose | None = None
        self.death_ticks = 0
        self.settings_index = 0
        self.settings_capture = False
        self.story: Dialogue = ()
        self.story_heading = ""
        self.story_index = 0
        self.transition_kind = ""
        self.transition_duration = 0
        self.transition_ticks = 0
        self.audio_events: tuple[str, ...] = ()
        self._message = ""
        self._message_ticks = 0
        self._return_point: ReturnPoint | None = None
        self._story_return = "play"
        self._archive_return = "title"
        self._selection_return = "title"
        self._settings_return = "title"
        self._resume_actions: frozenset[str] = frozenset()
        self._briefing_id = ""
        self._briefing_arrival = "room"
        self._assisted_attempt = False

    @property
    def presentation_motion(self) -> bool:
        return not self.progress.reduced_motion

    @property
    def settings_rows(self) -> tuple[tuple[str, str], ...]:
        rows = []
        for action, label in _SETTINGS_MENU:
            if action in ACTION_LABELS:
                value = " / ".join(key_name(key) for key in keys_for(action, self.progress.bindings))
            elif action == "defaults":
                value = "Enter"
            else:
                on = bool(getattr(self.progress, action))
                if action == "muted":
                    on = not on
                value = "On" if on else "Off"
            rows.append((label, value))
        return tuple(rows)

    def key_label(self, action: str) -> str:
        return key_name(keys_for(action, self.progress.bindings)[0])

    def capture_binding(self, key: int) -> None:
        """Consume the next physical key pressed while a binding row is active."""
        if self.mode != "settings" or not self.settings_capture:
            return
        if key == CANCEL_KEY:
            self.settings_capture = False
            self._announce("Binding unchanged.")
            return

        action, label = _SETTINGS_MENU[self.settings_index]
        if message := binding_error(self.progress.bindings, action, key):
            self._announce(message)
            return
        self.progress.bindings[action] = key
        self.settings_capture = False
        self._persist()
        self._announce(f"{label}: {key_name(key)}.")

    @property
    def notice(self) -> str:
        if self.save is not None and self.save.warning:
            return self.save.warning
        return self._message if self._message_ticks else ""

    @property
    def can_resume(self) -> bool:
        return bool(self.progress.cleared or self.progress.briefings)

    @property
    def collection_count(self) -> int:
        return len(self.progress.fragments & FRAGMENT_ROOMS) + len(self.progress.collectibles & ARCHIVE_ITEMS.keys())

    @property
    def collection_complete(self) -> bool:
        return self.collection_count == self.collection_total

    @property
    def using_archive(self) -> bool:
        return self.mode == "log" and self.story_heading == "Signal Archive"

    @property
    def resume_id(self) -> str:
        if self.is_unlocked(self.progress.current):
            return self.progress.current
        return next((room.id for room in MAIN_ROOMS if room.id not in self.progress.cleared), MAIN_ROOMS[-1].id)

    def is_unlocked(self, room_id: str) -> bool:
        room = ROOM_BY_ID.get(room_id)
        if room is None:
            return False
        if room_id == "overpressure":
            return len(self.progress.fragments) >= TRIAL_FRAGMENTS and all(
                stage.id in self.progress.cleared for stage in MAIN_ROOMS
            )
        if room.advanced:
            return (_COURSE_REQUIREMENTS[room_id] in self.progress.cleared
                    and (room_id not in _KEYED_TRIALS or HADAL_KEYS <= self.progress.collectibles))
        if room.secret:
            return room_id in self.progress.secrets
        return all(stage.id in self.progress.cleared for stage in MAIN_ROOMS[:ROOM_INDEX[room_id]])

    def lock_hint(self, room_id: str) -> str:
        if room_id == "overpressure":
            return "Clear the main route and find 8 fragments."
        if room_id in _KEYED_TRIALS and not HADAL_KEYS <= self.progress.collectibles:
            count = len(HADAL_KEYS & self.progress.collectibles)
            return f"Find both hidden seal cores ({count}/2)."
        if prerequisite := _COURSE_REQUIREMENTS.get(room_id):
            return f"Clear {ROOM_BY_ID[prerequisite].title} first."
        if ROOM_BY_ID[room_id].secret:
            return "Trace a hidden return lead in the station."
        return "Clear the preceding room to chart this dive."

    @property
    def next_advanced_room(self) -> RoomSpec | None:
        next_room = _COURSE_NEXT.get(self.room.id)
        return next_room if next_room and self.is_unlocked(next_room.id) else None

    @property
    def attempt_moves(self) -> set[str]:
        return self.world.used_techniques

    def _persist(self) -> None:
        if self.save is not None:
            self.save.write(self.progress)

    def _announce(self, message: str) -> None:
        self._message = message
        self._message_ticks = 126

    def _set_setting(self, setting: str, value: bool) -> None:
        setattr(self.progress, setting, value)
        if setting == "assist":
            self.world.assist = value
            self._assisted_attempt |= value

    def _settings_step(self, pressed: Collection[str]) -> None:
        if self.settings_capture:
            if "back" in pressed:
                self.capture_binding(CANCEL_KEY)
        elif "back" in pressed:
            self._message_ticks = 0
            self._transition(self._settings_return)
        elif "start" in pressed:
            action, _ = _SETTINGS_MENU[self.settings_index]
            if action in ACTION_LABELS:
                self.settings_capture = True
                self._message_ticks = 0
            elif action == "defaults":
                self.progress.bindings.clear()
                for setting in _SETTINGS_TOGGLES:
                    self._set_setting(setting, False)
                self._persist()
                self._announce("Defaults restored.")
            else:
                self._set_setting(action, not getattr(self.progress, action))
                self._persist()
        else:
            direction = int("down" in pressed) - int("up" in pressed)
            self.settings_index = (self.settings_index + direction) % len(_SETTINGS_MENU)

    def _transition(self, mode: str, kind: str = "menu") -> None:
        self.mode = mode
        self.transition_kind = kind
        self.transition_duration = TRANSITION_DURATIONS[kind]
        self.transition_ticks = self.transition_duration

    def _resume(self, pressed: Collection[str], kind: str = "resume") -> None:
        self._resume_actions = RESUME_ACTIONS.intersection(pressed)
        self._transition("play", kind)

    def _select(self) -> None:
        self.selection = ROOM_INDEX[self.room.id if self.mode != "title" else self.resume_id]
        self._selection_return = self.mode if self.mode in {"pause", "win"} else "title"
        self._message_ticks = 0
        self._transition("select")

    def _enter(self, room_id: str, *, briefing: bool = True, arrival: str = "room",
               world: World | None = None, assisted: bool = False) -> None:
        self.room = ROOM_BY_ID[room_id]
        self.world = world if world is not None else load_room(self.room)
        self.passage = None
        self.room_started = self.ticks
        self._resume_actions = frozenset()
        self.death_pose = None
        self.death_ticks = 0
        self._prepare_world(self.room, self.world)
        self._assisted_attempt = assisted or self.progress.assist
        self._transition("play", arrival)
        self._message_ticks = 0
        if not self.room.optional and self.progress.current != room_id:
            self.progress.current = room_id
            self._persist()
        if briefing and self.room.briefing and room_id not in self.progress.briefings:
            self._show_story(self.room.title, self.room.briefing, briefing_id=room_id)
            self._briefing_arrival = arrival

    def _prepare_world(self, room: RoomSpec, world: World) -> None:
        world.assist = self.progress.assist
        if room.id in self.progress.fragments:
            world.fragments.update((col, row) for row, line in enumerate(world.tiles)
                                   for col, tile in enumerate(line) if tile == "*")
        for item in room.items:
            if f"{room.id}:{item.kind}" in self.progress.collectibles:
                world.collected_pickups[item.kind].update(world.pickup_positions[item.kind])

    def _start_passage(self, room_id: str, *, return_to: ReturnPoint | None = None,
                       arrival_notice: str = "") -> None:
        target_room = ROOM_BY_ID[room_id]
        target_world = return_to.world if return_to is not None else load_room(target_room)
        self._prepare_world(target_room, target_world)
        link = passage_link(self.room.id, room_id)
        if link is None:
            raise ValueError(f"No passage connects {self.room.id} to {room_id}")
        dialogue = PASSAGE_DIALOGUE.get(room_id, ()) if room_id not in self.progress.briefings else ()
        duration = 170 if dialogue else 76 if link.kind == "chapter" else 36
        self.passage = Passage(
            self.room, self.world, target_room, target_world, link, duration,
            briefing=return_to is None, dialogue=dialogue,
            assisted=return_to.assisted if return_to is not None else False, arrival_notice=arrival_notice,
        )
        self._transition("passage", "continuous")
        if "secret" not in self.audio_events:
            if link.kind == "chapter":
                cue = "chapter_transfer"
            else:
                cue = "passage_current" if link.style == "shaft" else "bulkhead"
            self.audio_events += (cue,)

    def _advance_passage(self, pressed: Collection[str]) -> None:
        passage = self.passage
        assert passage is not None
        if "back" in pressed:
            self._transition("pause", "continuous")
            return
        passage.elapsed += 1
        if passage.elapsed < passage.duration:
            return

        room_id = passage.target_room.id
        if passage.dialogue:
            self.progress.briefings.add(room_id)
            self._persist()
        self._enter(room_id, briefing=passage.briefing, arrival="continuous", world=passage.target_world,
                    assisted=passage.assisted)
        if passage.arrival_notice:
            self._announce(passage.arrival_notice)

    def _show_story(
        self, heading: str, lines: Dialogue, *, after: str = "play", briefing_id: str = ""
    ) -> None:
        self.story = lines
        self.story_heading = heading
        self.story_index = 0
        self._story_return = after
        self._briefing_id = briefing_id
        self._transition("log")

    def _close_story(self, pressed: Collection[str] = ()) -> None:
        briefing = bool(self._briefing_id)
        if briefing:
            self.progress.briefings.add(self._briefing_id)
            self._briefing_id = ""
            self._persist()
        if self._story_return == "play":
            self._resume(pressed, self._briefing_arrival if briefing else "resume")
        else:
            self._transition(self._story_return)

    def _journal(self) -> None:
        pages = tuple(
            (room.title.upper(), f"{speaker}: {line}")
            for room in ROOMS if room.id in self.progress.logs
            for speaker, line in room.terminal
        )
        pages += tuple((speaker, line) for room_id, dialogue in PASSAGE_DIALOGUE.items()
                       if room_id in self.progress.briefings for speaker, line in dialogue)
        if self.progress.hidden_ending:
            pages += (("NEREID-3", "We received your roll call. There are six of us."),)
        pages += tuple((item.title.upper(), item.note) for key, item in ARCHIVE_ITEMS.items()
                       if key in self.progress.collectibles)
        count = f"{self.collection_count}/{self.collection_total} pieces recovered."
        clue = "Trace spare return lines to find the two seals." if not self.collection_complete else "The full recording is ready to replay."
        self._show_story("Signal Archive", (("ARCHIVE", f"{count} {clue}"), *pages), after=self.mode)

    def _show_archive_reward(self) -> None:
        self._archive_return = self.mode
        self.audio_events += ("archive_complete",)
        self._transition("archive_complete")

    def _finish_room(self) -> None:
        opening_course = self.room.id == COURSE_ENTRY and not self.is_unlocked(ADVANCED_ROOMS[0].id)
        self.progress.cleared.add(self.room.id)
        ticks = self.world.elapsed_ticks
        previous = self.progress.best.get(self.room.id)
        if not self._assisted_attempt and (previous is None or ticks < previous):
            self.progress.best[self.room.id] = ticks
        if self.room.id == MAIN_ROOMS[-1].id:
            hidden = _STORY_RELAYS.issubset(self.progress.cleared)
            self.progress.hidden_ending |= hidden
            heading = "A Reply in the Dark" if hidden else "A Light for the Lost"
            self._show_story(heading, HIDDEN_ENDING if hidden else ENDING, after="win")
        elif self.room.optional:
            self._transition("room_clear")
        else:
            next_room = MAIN_ROOMS[ROOM_INDEX[self.room.id] + 1]
            self.progress.current = next_room.id
            self.audio_events = tuple(event for event in self.audio_events if event != "win")
            notice = "Pressure course opened. Find it on the chart." if opening_course else ""
            self._start_passage(next_room.id, arrival_notice=notice)
        self._persist()

    def _next_room(self) -> None:
        if self.room.advanced:
            next_room = self.next_advanced_room
            if next_room is None:
                self._select()
            else:
                self._start_passage(next_room.id)
        elif self._return_point is not None:
            parent, self._return_point = self._return_point, None
            self._start_passage(parent.room.id, return_to=parent)
        else:
            self._select()

    def _play(self, held: Collection[str], pressed: Collection[str]) -> None:
        if "back" in pressed:
            self._transition("pause")
            return
        if "restart" in pressed:
            self._enter(self.room.id, briefing=False)
            return

        previous_deaths = self.world.deaths
        self.world.step(held, pressed)
        self.run_ticks += 1
        self.run_deaths += self.world.deaths - previous_deaths
        self.audio_events = tuple(self.world.events)
        self.visual_cues.extend(VisualCue(self.ticks, self.room.id, cue) for cue in self.world.feedback)

        if self.world.deaths > previous_deaths:
            self.death_pose = self.world.death_pose
            self.death_ticks = 0
            self.mode = "death"
            return

        was_complete = self.collection_complete
        self._collect_room_items()
        if "beacon_locked" in self.world.events:
            missing = ", ".join(name for move, name in _TECHNIQUE_NAMES.items()
                                if move in self.world.required_techniques - self.attempt_moves)
            self._announce(f"Beacon waiting for {missing}.")
        if self.world.won:
            self._finish_room()
        elif "secret" in self.world.events and self.room.branch:
            self._return_point = ReturnPoint(self.room, self.world, self._assisted_attempt)
            self.progress.secrets.add(self.room.branch)
            self._persist()
            self._start_passage(self.room.branch)
        elif "log" in self.world.events and self.room.terminal:
            self.progress.logs.add(self.room.id)
            self._persist()
            self._show_story("Recovered Transmission", self.room.terminal)
        if self.collection_complete and not was_complete:
            self._show_archive_reward()

    def _collect_room_items(self) -> None:
        picked = []
        if "fragment" in self.audio_events and self.room.id not in self.progress.fragments:
            self.progress.fragments.add(self.room.id)
            picked.append("Signal fragment")
        for item in self.room.items:
            key = f"{self.room.id}:{item.kind}"
            if item.kind in self.audio_events and key not in self.progress.collectibles:
                self.progress.collectibles.add(key)
                picked.append(item.title)
        if picked:
            self._persist()
            self._announce(f"{', '.join(picked)} recovered.")

    def _advance_death(self, pressed: Collection[str]) -> None:
        if "back" in pressed:
            self._transition("pause")
        elif "restart" in pressed:
            self._enter(self.room.id, briefing=False)
        elif self.death_ticks + 1 < self.death_duration:
            self.death_ticks += 1
        else:
            self.death_pose = None
            self.death_ticks = 0
            self.world.flash_ticks = 0
            self.mode = "play"

    def step(self, held: Collection[str] = (), pressed: Collection[str] = ()) -> None:
        self.ticks += 1
        self.transition_ticks = max(0, self.transition_ticks - 1)
        self._message_ticks = max(0, self._message_ticks - 1)
        self.audio_events = ()

        if "debug" in pressed:
            self.debug = not self.debug
        for action, setting in (("assist", "assist"), ("motion", "reduced_motion"), ("mute", "muted")):
            if action in pressed:
                self._set_setting(setting, not getattr(self.progress, setting))
                self._persist()

        if self.mode == "play":
            if self._resume_actions:
                pressed = self._resume_actions.union(pressed)
                self._resume_actions = frozenset()
            self._play(held, pressed)
        elif self.mode == "passage":
            self._advance_passage(pressed)
        elif self.mode == "death":
            self._advance_death(pressed)
        elif self.mode == "settings":
            self._settings_step(pressed)
        elif self.mode == "archive_complete":
            if "back" in pressed or "start" in pressed:
                if self._archive_return == "play":
                    self._resume(pressed)
                else:
                    self._transition(self._archive_return, "continuous" if self._archive_return == "passage" else "menu")
        elif self.mode == "log":
            if "journal" in pressed and self.using_archive and self.collection_complete:
                self._show_archive_reward()
            elif "back" in pressed:
                self._close_story(pressed)
            elif "start" in pressed or "interact" in pressed:
                if self.story_index + 1 == len(self.story):
                    self._close_story(pressed)
                else:
                    self.story_index += 1
        elif self.mode == "select":
            if "back" in pressed:
                self._transition(self._selection_return)
            elif "start" in pressed:
                chosen = self.rooms[self.selection].id
                if self.is_unlocked(chosen):
                    self._return_point = None
                    self._enter(chosen)
                else:
                    self._announce(self.lock_hint(chosen))
            else:
                self.selection = chart_step(
                    self.selection,
                    horizontal=int("right" in pressed) - int("left" in pressed),
                    vertical=int("down" in pressed) - int("up" in pressed),
                )
        elif "settings" in pressed and self.mode in {"title", "pause"}:
            self._settings_return = self.mode
            self.settings_index = 0
            self.settings_capture = False
            self._message_ticks = 0
            self._transition("settings")
        elif "journal" in pressed and self.mode in {"title", "pause"}:
            self._journal()
        elif "select" in pressed or (self.mode == "win" and "start" in pressed):
            self._select()
        elif self.mode == "title" and "start" in pressed:
            self._return_point = None
            self._enter(self.resume_id)
        elif self.mode == "pause" and ("start" in pressed or "back" in pressed):
            if self.death_pose is not None:
                self.mode = "death"
                self.transition_ticks = 0
            elif self.passage is not None:
                self._transition("passage", "continuous")
            else:
                self._resume(pressed)
        elif self.mode == "room_clear" and "start" in pressed:
            self._next_room()
        elif "back" in pressed:
            self._transition("title")
