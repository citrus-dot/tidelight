"""Read-only presentation models consumed by the pygame view layer."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import TYPE_CHECKING, ClassVar

if TYPE_CHECKING:
    from .campaign import CampaignGame, Passage
    from .passage_layout import PassageLink
    from .story import ArchiveItem, RoomSpec
    from .world import DeathPose, FeedbackCue, Player, World


class _ModelFacade:
    """Expose only an explicit allowlist of read-only model attributes."""

    __slots__ = ("_model",)
    _FIELDS: ClassVar[frozenset[str]] = frozenset()

    def __init__(self, model: object) -> None:
        object.__setattr__(self, "_model", model)

    @property
    def identity(self) -> int:
        return id(object.__getattribute__(self, "_model"))

    def __getattr__(self, name: str) -> object:
        if name in type(self)._FIELDS:
            return getattr(object.__getattribute__(self, "_model"), name)
        raise AttributeError(f"{type(self).__name__} has no presentation field {name!r}")


class PlayerViewModel(_ModelFacade):
    _FIELDS = frozenset({"x", "y", "w", "h", "vx", "vy", "facing", "grounded", "state", "energy", "dash_ready"})

    def __init__(self, player: Player) -> None:
        super().__init__(player)


class LevelViewModel(_ModelFacade):
    _FIELDS = frozenset({
        "tiles", "width", "height", "elapsed_ticks", "deaths", "won",
        "shake_ticks", "shake_dir", "flash_ticks", "jump_flash_ticks",
        "dash_ticks", "dash_cooldown", "freeze_ticks", "coyote_ticks",
        "jump_buffer_ticks", "charge_at", "charge_ticks",
        "near_log_at", "near_secret_at", "near_charge_at",
        "near_log", "near_secret", "near_charge",
        "echo_ticks", "echo_at", "near_echo", "near_echo_at",
    })

    def __init__(self, world: World) -> None:
        super().__init__(world)

    @property
    def _world(self) -> World:
        return object.__getattribute__(self, "_model")

    @property
    def player(self) -> PlayerViewModel:
        return PlayerViewModel(self._world.player)

    @property
    def broken(self) -> frozenset[tuple[int, int]]:
        return frozenset(self._world.broken)

    @property
    def fragments(self) -> frozenset[tuple[int, int]]:
        return frozenset(self._world.fragments)

    @property
    def used_techniques(self) -> frozenset[str]:
        return frozenset(self._world.used_techniques)

    @property
    def required_techniques(self) -> frozenset[str]:
        return frozenset(self._world.required_techniques)

    @property
    def events(self) -> tuple[str, ...]:
        return tuple(self._world.events)

    @property
    def feedback(self) -> tuple[FeedbackCue, ...]:
        return tuple(self._world.feedback)

    @property
    def trail(self) -> tuple[tuple[float, float], ...]:
        return tuple(self._world.trail)

    @property
    def collected_pickups(self) -> Mapping[str, frozenset[tuple[int, int]]]:
        return MappingProxyType({
            kind: frozenset(cells) for kind, cells in self._world.collected_pickups.items()
        })

    def relay_ready(self, column: int, row: int) -> bool:
        return self._world.relay_ready(column, row)


class ArchiveItemViewModel(_ModelFacade):
    _FIELDS = frozenset({"kind", "title", "note"})

    def __init__(self, item: ArchiveItem) -> None:
        super().__init__(item)


class RoomViewModel(_ModelFacade):
    _FIELDS = frozenset({
        "id", "title", "subtitle", "chapter", "hint", "branch",
        "secret", "advanced", "track", "optional",
    })

    def __init__(self, room: RoomSpec) -> None:
        super().__init__(room)

    @property
    def items(self) -> tuple[ArchiveItemViewModel, ...]:
        return tuple(ArchiveItemViewModel(item) for item in self._model.items)


class ProgressViewModel(_ModelFacade):
    _FIELDS = frozenset({
        "current", "hidden_ending", "assist", "reduced_motion", "muted", "bindings",
    })

    @property
    def cleared(self) -> frozenset[str]:
        return frozenset(self._model.cleared)

    @property
    def fragments(self) -> frozenset[str]:
        return frozenset(self._model.fragments)

    @property
    def collectibles(self) -> frozenset[str]:
        return frozenset(self._model.collectibles)

    @property
    def logs(self) -> frozenset[str]:
        return frozenset(self._model.logs)

    @property
    def secrets(self) -> frozenset[str]:
        return frozenset(self._model.secrets)

    @property
    def briefings(self) -> frozenset[str]:
        return frozenset(self._model.briefings)

    @property
    def best(self) -> Mapping[str, int]:
        return MappingProxyType(dict(self._model.best))


class DeathPoseViewModel(_ModelFacade):
    _FIELDS = frozenset({"x", "y", "facing"})

    def __init__(self, pose: DeathPose) -> None:
        super().__init__(pose)


class PassageViewModel(_ModelFacade):
    _FIELDS = frozenset({
        "duration", "briefing", "dialogue", "assisted", "arrival_notice",
        "elapsed", "progress", "chapter_lines",
    })

    def __init__(self, passage: Passage) -> None:
        super().__init__(passage)

    @property
    def _passage(self) -> Passage:
        return object.__getattribute__(self, "_model")

    @property
    def source_room(self) -> RoomViewModel:
        return RoomViewModel(self._passage.source_room)

    @property
    def target_room(self) -> RoomViewModel:
        return RoomViewModel(self._passage.target_room)

    @property
    def source_world(self) -> LevelViewModel:
        return LevelViewModel(self._passage.source_world)

    @property
    def target_world(self) -> LevelViewModel:
        return LevelViewModel(self._passage.target_world)

    @property
    def link(self) -> PassageLink:
        return self._passage.link


class CampaignViewModel(_ModelFacade):
    """One read-only presentation snapshot of a ``CampaignGame`` frame."""

    _FIELDS = frozenset({
        "mode", "ticks", "room_started", "selection", "debug",
        "death_ticks", "death_duration", "story", "story_heading", "story_index",
        "transition_kind", "transition_duration", "transition_ticks",
        "run_ticks", "run_deaths", "settings_index", "settings_capture",
        "chapters", "collection_total", "notice", "can_resume",
        "collection_count", "collection_complete", "using_archive",
        "presentation_motion", "settings_rows",
    })

    def __init__(self, game: CampaignGame) -> None:
        super().__init__(game)
        self._rooms = tuple(RoomViewModel(room) for room in game.rooms)

    @property
    def _game(self) -> CampaignGame:
        return object.__getattribute__(self, "_model")

    @property
    def world(self) -> LevelViewModel:
        return LevelViewModel(self._game.world)

    @property
    def room(self) -> RoomViewModel:
        return RoomViewModel(self._game.room)

    @property
    def progress(self) -> ProgressViewModel:
        return ProgressViewModel(self._game.progress)

    @property
    def passage(self) -> PassageViewModel | None:
        passage = self._game.passage
        return PassageViewModel(passage) if passage is not None else None

    @property
    def rooms(self) -> tuple[RoomViewModel, ...]:
        return self._rooms

    @property
    def death_pose(self) -> DeathPoseViewModel | None:
        pose = self._game.death_pose
        return DeathPoseViewModel(pose) if pose is not None else None

    @property
    def visual_cues(self) -> tuple[object, ...]:
        return tuple(self._game.visual_cues)

    @property
    def next_advanced_room(self) -> RoomViewModel | None:
        room = self._game.next_advanced_room
        return RoomViewModel(room) if room is not None else None

    @property
    def attempt_moves(self) -> frozenset[str]:
        return frozenset(self._game.attempt_moves)

    def key_label(self, action: str) -> str:
        return self._game.key_label(action)

    def is_unlocked(self, room_id: str) -> bool:
        return self._game.is_unlocked(room_id)

    def lock_hint(self, room_id: str) -> str:
        return self._game.lock_hint(room_id)
