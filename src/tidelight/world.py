"""Deterministic movement and room rules for TideLight."""

from collections.abc import Collection, Iterator
from dataclasses import dataclass
from math import ceil, floor, hypot, sqrt
from typing import ClassVar, Literal


TILE_SIZE = 8
ROOM_COLUMNS = 40
ROOM_ROWS = 22
TICK_HZ = 60
DT = 1 / TICK_HZ

RUN_SPEED = 112.0
GROUND_ACCELERATION = 980.0
AIR_ACCELERATION = 700.0
GROUND_BRAKING = 1350.0
GRAVITY = 860.0
MAX_FALL = 188.0
FAST_FALL_GRAVITY = 1320.0
FAST_MAX_FALL = 265.0
JUMP_SPEED = 228.0
JUMP_CUT_SPEED = 95.0
COYOTE_TICKS = 6
INPUT_BUFFER_TICKS = 6
INTERACT_BUFFER_TICKS = 4
DIRECTION_AXES = (("left", "right"), ("up", "down"))

DASH_SPEED = 300.0
DASH_TRAVEL_TICKS = 8
DASH_FREEZE_TICKS = 2
DASH_COOLDOWN_TICKS = 12
DASH_EXIT_SPEED_X = 105.0
DASH_EXIT_SPEED_Y = 95.0
ADVANCED_WINDOW_TICKS = 8
SHORT_TAKEOFF_WINDOW_TICKS = 6
ADVANCED_LOCK_TICKS = 8
WALL_BOUNCE_REACH = 3.0
ADVANCED_SPEEDS = {
    "hyper_dash": (245.0, 157.0),
    "wave_dash": (235.0, 193.0),
    "wall_bounce": (162.0, 292.0),
    "super_dash": (255.0, 237.0),
}
CHARGE_RIG_TICKS = 12
CHARGE_LAUNCH_SPEED_X = 310.0
CHARGE_LAUNCH_SPEED_Y = 144.0
CHARGE_LAUNCH_LOCK_TICKS = 14

WALL_REACH = 1.0
WALL_SLIDE_SPEED = 49.0
WALL_JUMP_SPEED_X = 155.0
WALL_JUMP_SPEED_Y = 220.0
WALL_JUMP_LOCK_TICKS = 7
NEUTRAL_JUMP_REACH = 2.0
NEUTRAL_JUMP_SPEED_X = 90.0
NEUTRAL_JUMP_SPEED_Y = 213.0
NEUTRAL_JUMP_LOCK_TICKS = 2
CLIMB_SPEED = 53.0
MAX_ENERGY = 300
GROUND_PROBE = 0.05
CURRENT_ACCELERATION = 720.0
CURRENT_RISE_SPEED = 84.0
CURRENT_MAX_FALL = 64.0
JET_LAUNCH_SPEED = 315.0
JET_SURFACE_OFFSET = 2
RELAY_REGEN_TICKS = 2 * TICK_HZ
INTERACT_REACH = TILE_SIZE
ECHO_TICKS = 72
ECHO_PULSE_TICKS = (0, 16, 32)
CORNER_CLEARANCE = 2
PICKUP_TILES = {"r": "relic", "m": "memo", "a": "core"}

Cell = tuple[int, int]
Interaction = tuple[str, Cell]


@dataclass(slots=True)
class Player:
    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0
    facing: int = 1
    grounded: bool = False
    wall: int = 0
    state: str = "air"
    energy: int = MAX_ENERGY
    _dash_charge: bool = True
    _dash_cooldown: int = 0

    w: ClassVar[int] = 6
    h: ClassVar[int] = 10

    @property
    def dash_ready(self) -> bool:
        return self._dash_charge and self._dash_cooldown == 0


@dataclass(frozen=True, slots=True)
class DeathPose:
    x: float
    y: float
    facing: int


@dataclass(frozen=True, slots=True)
class FeedbackCue:
    kind: str
    x: float
    y: float
    dx: float = 0.0
    dy: float = 0.0


@dataclass(frozen=True, slots=True)
class _Takeoff:
    kind: str
    direction: int
    last_tick: int


class World:
    def __init__(self, tiles: tuple[str, ...]) -> None:
        if len(tiles) != ROOM_ROWS or any(len(row) != ROOM_COLUMNS for row in tiles):
            raise ValueError(f"Room must contain {ROOM_ROWS} rows of {ROOM_COLUMNS} tiles")

        self.tiles = tiles
        self.width = ROOM_COLUMNS
        self.height = ROOM_ROWS
        self._pixel_width = ROOM_COLUMNS * TILE_SIZE
        self._pixel_height = ROOM_ROWS * TILE_SIZE
        self.assist = False
        # Feature toggles used by tests and focused simulations. Campaign rooms keep them on.
        self.responsive_input = True
        self.advanced_moves = True
        self.super_dashes = True
        self.neutral_jumps = True
        self.required_techniques: frozenset[str] = frozenset()
        self.broken: set[Cell] = set()
        starts: list[tuple[int, int]] = []
        beacons: list[tuple[int, int]] = []
        self._hazards: list[tuple[int, int]] = []
        features: dict[str, set[Cell]] = {tile: set() for tile in (*"UJE*L?!Q", *PICKUP_TILES)}
        for row, tiles_row in enumerate(tiles):
            for column, tile in enumerate(tiles_row):
                position = column * TILE_SIZE, row * TILE_SIZE
                if tile == "P":
                    starts.append(position)
                elif tile == "B":
                    beacons.append(position)
                elif tile == "^":
                    self._hazards.append(position)
                elif tile in features:
                    features[tile].add((column, row))
                elif tile not in ".#%o~":
                    raise ValueError(f"Unknown tile {tile!r} at row {row + 1}, column {column + 1}")

        if len(starts) != 1 or len(beacons) != 1:
            raise ValueError("Room must contain exactly one P (spawn) and one B (beacon)")

        tile_x, tile_y = starts[0]
        spawn_x = tile_x + (TILE_SIZE - Player.w) / 2
        spawn_y = tile_y + TILE_SIZE - Player.h
        spawn_solids = self._solid_tiles(
            spawn_x, spawn_y, spawn_x + Player.w, spawn_y + Player.h
        )
        if spawn_y < 0 or next(spawn_solids, None) is not None:
            raise ValueError("Spawn does not have enough space for the player")

        self._spawn = spawn_x, float(spawn_y)
        self._beacon = beacons[0]
        self._currents = features["U"]
        self._jets = features["J"]
        self._relays = features["E"]
        self._fragments = features["*"]
        self._logs = features["L"]
        self._secrets = features["?"]
        self._echoes = features["!"]
        self._charge_rigs = features["Q"]
        self.pickup_positions = {kind: frozenset(features[tile]) for tile, kind in PICKUP_TILES.items()}
        self.reset()

    @classmethod
    def from_text(cls, text: str) -> "World":
        return cls(tuple(text.splitlines()))

    @property
    def dash_cooldown(self) -> int:
        return self.player._dash_cooldown

    @property
    def in_current(self) -> bool:
        if not self._currents:
            return False
        player = self.player
        cells = self._cells(player.x, player.y, player.x + player.w, player.y + player.h)
        return any(cell in self._currents for cell in cells)

    @property
    def near_log_at(self) -> Cell | None:
        return self._nearest_interaction(self._logs)

    @property
    def near_log(self) -> bool:
        return self.near_log_at is not None

    @property
    def near_secret_at(self) -> Cell | None:
        return self._nearest_interaction(self._secrets)

    @property
    def near_secret(self) -> bool:
        return self.near_secret_at is not None

    @property
    def near_echo_at(self) -> Cell | None:
        return self._nearest_interaction(self._echoes)

    @property
    def near_echo(self) -> bool:
        return self.near_echo_at is not None

    @property
    def near_charge_at(self) -> Cell | None:
        if self.player.grounded:
            return self._nearest_interaction(self._charge_rigs, padding=0)
        return None

    @property
    def near_charge(self) -> bool:
        return self.near_charge_at is not None

    def relay_ready(self, column: int, row: int) -> bool:
        cell = column, row
        return cell in self._relays and self.elapsed_ticks >= self._relay_ready_at.get(cell, 0)

    def reset(self) -> None:
        """Start a fresh timed attempt."""
        self.deaths = 0
        self.elapsed_ticks = 0
        self.won = False
        self.death_pose: DeathPose | None = None
        self.fragments: set[Cell] = set()
        self.collected_pickups: dict[str, set[Cell]] = {kind: set() for kind in self.pickup_positions}
        self.events: list[str] = []
        self.feedback: list[FeedbackCue] = []
        self._respawn()

    def _respawn(self) -> None:
        self.broken.clear()
        self._relay_ready_at: dict[Cell, int] = {}
        self._relays_touching: set[Cell] = set()
        self._relay_refreshed_dash = False
        self.used_techniques: set[str] = set()
        self._touching_beacon = False
        self.player = Player(*self._spawn)
        self.coyote_ticks = 0
        self.jump_buffer_ticks = 0
        self.dash_buffer_ticks = 0
        self.interact_buffer_ticks = 0
        self.charge_at: Cell | None = None
        self.charge_ticks = 0
        self.echo_ticks = 0
        self.echo_at: Cell | None = None
        self.dash_ticks = 0
        self.freeze_ticks = 0
        self.shake_ticks = 0
        self.shake_dir = (0.0, 0.0)
        self.trail: list[tuple[float, float]] = []
        self.flash_ticks = 0
        self.jump_flash_ticks = 0
        self._direction_lock_ticks = 0
        self._direction_lock_speed = WALL_JUMP_SPEED_X
        self._dash_direction = (0.0, 0.0)
        self._dash_buffer_aim = (0, 0)
        self._dash_technique: str | None = None
        self._advanced_jump_queued = False
        self._takeoff: _Takeoff | None = None
        self._can_cut_jump = False
        self._update_contacts(self.player.facing)
        if self.player.grounded:
            self._land()

    def step(self, held: Collection[str] = (), pressed: Collection[str] = ()) -> None:
        """Advance one 60 Hz tick. `pressed` contains new action edges only."""
        self.events.clear()
        self.feedback.clear()
        if self.won:
            return

        self.elapsed_ticks += 1
        self.flash_ticks = max(0, self.flash_ticks - 1)
        self.jump_flash_ticks = max(0, self.jump_flash_ticks - 1)
        self.shake_ticks = max(0, self.shake_ticks - 1)
        self.echo_ticks = max(0, self.echo_ticks - 1)
        if not self.echo_ticks:
            self.echo_at = None

        horizontal = _axis(held, DIRECTION_AXES[0])
        vertical = _axis(held, DIRECTION_AXES[1])
        if "jump" in pressed:
            self.jump_buffer_ticks = INPUT_BUFFER_TICKS
        if "dash" in pressed:
            self.dash_buffer_ticks = INPUT_BUFFER_TICKS
            self._dash_buffer_aim = (
                _axis(held, DIRECTION_AXES[0], pressed), _axis(held, DIRECTION_AXES[1], pressed)
            )
        if "interact" in pressed:
            self.interact_buffer_ticks = INTERACT_BUFFER_TICKS
        interaction = self._interaction_target() if self.interact_buffer_ticks else None

        # The activation tick counts toward hitstop. Edges queue even during it.
        if self.freeze_ticks:
            self.freeze_ticks -= 1
            if self.freeze_ticks:
                self._finish_interaction(interaction, age=False)
                return

        player = self.player
        grounded_before_motion = player.grounded
        charge = self._update_charge_rig(held, pressed, horizontal)
        if charge == "hold":
            self._check_room_triggers(interaction)
            return
        if charge == "launch":
            self._apply_velocity()
        elif self.dash_ticks:
            if self._dash_technique and self.jump_buffer_ticks:
                self._advanced_jump_queued = True
            if self._dash_technique == "wall_bounce":
                wall = self._wall_at(player.facing, WALL_BOUNCE_REACH)
                if wall:
                    self._open_takeoff("wall_bounce", -wall)
            elif self._dash_technique == "super_dash" and player.grounded:
                self._open_takeoff("super_dash", player.facing)
            if self._launch_takeoff():
                self._apply_velocity()
            else:
                self._travel_dash()
        else:
            if self.trail:
                self.trail.pop(0)
            player._dash_cooldown = max(0, player._dash_cooldown - 1)
            if self.assist:
                player._dash_charge = True
                player.energy = MAX_ENERGY
            self._update_contacts(horizontal or player.facing)
            grounded_before_motion = player.grounded
            if player.grounded:
                self._land()

            if self.dash_buffer_ticks and player.dash_ready:
                aim = horizontal, vertical
                if self.responsive_input and ("dash" in pressed or not any(aim)):
                    aim = self._dash_buffer_aim
                self._begin_dash(*aim)
                self._finish_interaction(interaction, age=False)
                return

            if self._launch_takeoff():
                self._apply_velocity()
            else:
                self._move_normally(held, horizontal, vertical)

        self._update_contacts(horizontal or player.facing)
        if player.grounded and not grounded_before_motion:
            self.events.append("land")
        if player.grounded and not self.dash_ticks:
            self._land()
        self.jump_buffer_ticks = max(0, self.jump_buffer_ticks - 1)
        self.dash_buffer_ticks = max(0, self.dash_buffer_ticks - 1)
        self._check_room_triggers(interaction)

    def _land(self) -> None:
        player = self.player
        player.state = "run"
        player.vy = min(player.vy, 0.0)
        player.energy = MAX_ENERGY
        if not player._dash_charge:
            self.events.append("recharge")
        player._dash_charge = True
        self.coyote_ticks = COYOTE_TICKS
        self._direction_lock_ticks = 0
        self._can_cut_jump = False

    def _begin_dash(self, horizontal: int, vertical: int) -> None:
        player = self.player
        if not horizontal and not vertical:
            horizontal = player.facing
        length = sqrt(2) if horizontal and vertical else 1.0
        dx, dy = horizontal / length, vertical / length
        if horizontal:
            player.facing = horizontal

        self._takeoff = None
        self._dash_technique = None
        self._advanced_jump_queued = False
        if self.advanced_moves:
            if horizontal and vertical > 0:
                self._dash_technique = "hyper_dash" if player.grounded else "wave_dash"
            elif not horizontal and vertical < 0:
                self._dash_technique = "wall_bounce"
            elif self.super_dashes and horizontal and not vertical and player.grounded:
                self._dash_technique = "super_dash"

        self._dash_direction = dx, dy
        player.vx, player.vy = dx * DASH_SPEED, dy * DASH_SPEED
        player.state = "dash"
        player._dash_charge = False
        self._relay_refreshed_dash = False
        self.dash_buffer_ticks = 0
        self.dash_ticks = DASH_TRAVEL_TICKS
        self.freeze_ticks = DASH_FREEZE_TICKS
        self.shake_ticks = 12
        self.shake_dir = dx, dy
        self.trail.clear()
        self._can_cut_jump = False
        self._direction_lock_ticks = 0
        self.coyote_ticks = 0
        self.events.append("dash")

    def _travel_dash(self) -> None:
        player = self.player
        self.trail.append((player.x, player.y))
        if len(self.trail) > 6:
            self.trail.pop(0)

        blocked_x, blocked_y, jet = self._apply_velocity()
        self.dash_ticks -= 1
        if blocked_x or blocked_y or self.dash_ticks == 0:
            dx, dy = self._dash_direction
            self._end_dash()
            player.vx = 0.0 if blocked_x else dx * DASH_EXIT_SPEED_X
            if not jet:
                player.vy = 0.0 if blocked_y else dy * DASH_EXIT_SPEED_Y
            player.state = "air"

            if self._dash_technique in ("hyper_dash", "wave_dash") and blocked_y and not jet:
                self._open_takeoff(self._dash_technique, 1 if dx > 0 else -1)
            elif self._takeoff is None:
                self._advanced_jump_queued = False
            self._dash_technique = None

    def _end_dash(self) -> None:
        self.dash_ticks = 0
        self.player._dash_cooldown = 0 if self._relay_refreshed_dash else DASH_COOLDOWN_TICKS
        if self.assist:
            self.player._dash_charge = True

    def _open_takeoff(self, kind: str, direction: int) -> None:
        window = ADVANCED_WINDOW_TICKS if kind in ("hyper_dash", "wave_dash") else SHORT_TAKEOFF_WINDOW_TICKS
        self._takeoff = _Takeoff(kind, direction, self.elapsed_ticks + window)

    def _launch_takeoff(self) -> bool:
        takeoff = self._takeoff
        if not self.advanced_moves or takeoff is None:
            return False
        if self.elapsed_ticks > takeoff.last_tick:
            self._takeoff = None
            self._advanced_jump_queued = False
            return False
        if not (self.jump_buffer_ticks or self._advanced_jump_queued):
            return False

        player = self.player
        if takeoff.kind == "wall_bounce":
            wall = self._wall_at(-takeoff.direction, WALL_BOUNCE_REACH)
            if player.grounded or wall != -takeoff.direction:
                return False
        elif not player.grounded:
            return False

        if self.dash_ticks:
            self._end_dash()
        if takeoff.kind == "wave_dash":
            player._dash_charge = True
            player._dash_cooldown = 0

        speed_x, speed_y = ADVANCED_SPEEDS[takeoff.kind]
        self._launch_jump(takeoff.direction, speed_x, speed_y, ADVANCED_LOCK_TICKS)
        self._takeoff = None
        self._dash_technique = None
        self._advanced_jump_queued = False
        self._record_technique(takeoff.kind)
        return True

    def _update_charge_rig(self, held: Collection[str], pressed: Collection[str],
                           horizontal: int) -> Literal["hold", "launch"] | None:
        if self.charge_at is None:
            if self.dash_ticks or "dash" not in pressed or "dash" not in held or self.jump_buffer_ticks:
                return None
            self.charge_at = self.near_charge_at
            if self.charge_at is None:
                return None

        cell = self.charge_at
        player = self.player
        on_rig = player.grounded and next(self._touched_cells((cell,)), None) is not None
        if on_rig and "jump" not in pressed and "dash" in held:
            player.facing = horizontal or player.facing
            player.vx = 0.0
            player._dash_cooldown = max(0, player._dash_cooldown - 1)
            self.dash_buffer_ticks = 0
            self.charge_ticks = min(CHARGE_RIG_TICKS, self.charge_ticks + 1)
            return "hold"

        charged = self.charge_ticks == CHARGE_RIG_TICKS
        self.charge_at = None
        self.charge_ticks = 0
        if not on_rig or "jump" in pressed:
            return None
        if not charged:
            # A tap at the rig still acts as a normal dash on release.
            self.dash_buffer_ticks = INPUT_BUFFER_TICKS
            self._dash_buffer_aim = (horizontal or player.facing, 0)
            return None

        self._launch_jump(horizontal or player.facing, CHARGE_LAUNCH_SPEED_X,
                          CHARGE_LAUNCH_SPEED_Y, CHARGE_LAUNCH_LOCK_TICKS)
        self._can_cut_jump = False
        self._takeoff = None
        self._advanced_jump_queued = False
        self._record_technique("charge_launch", cell)
        return "launch"

    def _move_normally(self, held: Collection[str], horizontal: int, vertical: int) -> None:
        player = self.player
        was_grounded = player.grounded
        did_jump = False
        if self.jump_buffer_ticks:
            if was_grounded or self.coyote_ticks:
                self._start_jump(JUMP_SPEED)
                self.events.append("jump")
                if not was_grounded and self.advanced_moves:
                    self._record_technique("coyote_jump")
                did_jump = True
            elif not self._direction_lock_ticks:
                did_jump = self._try_wall_jump(held)

        if not did_jump and not was_grounded:
            self.coyote_ticks = max(0, self.coyote_ticks - 1)

        # Grabbing while standing still should leave the player on the ground.
        if not did_jump and (not was_grounded or vertical < 0) and self._can_climb(held):
            self._climb(vertical)
            return

        if self._direction_lock_ticks:
            if not did_jump:
                self._direction_lock_ticks -= 1
            target = player.facing * self._direction_lock_speed
            player.vx = _approach(player.vx, target, AIR_ACCELERATION * DT)
        else:
            if horizontal:
                player.facing = horizontal
            acceleration = GROUND_ACCELERATION if was_grounded else AIR_ACCELERATION
            if was_grounded and not horizontal:
                acceleration = GROUND_BRAKING
            player.vx = _approach(player.vx, horizontal * RUN_SPEED, acceleration * DT)

        if not did_jump:
            if self._can_cut_jump and "jump" not in held:
                player.vy = max(player.vy, -JUMP_CUT_SPEED)
                self._can_cut_jump = False

            if self.in_current:
                player.vy = _approach(
                    min(player.vy, CURRENT_MAX_FALL), -CURRENT_RISE_SPEED, CURRENT_ACCELERATION * DT
                )
            else:
                fast_fall = vertical > 0 and player.vy >= 0
                gravity = FAST_FALL_GRAVITY if fast_fall else GRAVITY
                fall_speed = FAST_MAX_FALL if fast_fall else MAX_FALL
                player.vy = min(player.vy + gravity * DT, fall_speed)

        player.state = "air"
        if not was_grounded and player.vy > 0 and player.wall and horizontal == player.wall:
            player.vy = min(player.vy, WALL_SLIDE_SPEED)
            player.state = "slide"
        if player.vy >= 0:
            self._can_cut_jump = False
        corner_direction = horizontal if self.responsive_input and self._can_cut_jump and not self._direction_lock_ticks else 0
        self._apply_velocity(corner_direction=corner_direction)

    def _start_jump(self, speed: float) -> None:
        self.player.vy = -speed
        self.jump_buffer_ticks = 0
        self.coyote_ticks = 0
        self.jump_flash_ticks = 8
        self._can_cut_jump = True

    def _launch_jump(self, direction: int, speed_x: float, speed_y: float, lock_ticks: int) -> None:
        player = self.player
        player.facing = direction
        player.vx = direction * speed_x
        player.state = "air"
        self._direction_lock_ticks = lock_ticks
        self._direction_lock_speed = speed_x
        self._start_jump(speed_y)

    def _try_wall_jump(self, held: Collection[str]) -> bool:
        player = self.player
        if self.neutral_jumps and not any(key in held for key in ("left", "right", "grab")):
            wall = self._wall_at(player.facing, NEUTRAL_JUMP_REACH)
            if wall:
                self._launch_jump(-wall, NEUTRAL_JUMP_SPEED_X, NEUTRAL_JUMP_SPEED_Y, NEUTRAL_JUMP_LOCK_TICKS)
                self._record_technique("neutral_jump")
                return True
        if player.wall:
            self._launch_jump(-player.wall, WALL_JUMP_SPEED_X, WALL_JUMP_SPEED_Y, WALL_JUMP_LOCK_TICKS)
            self.events.append("wall_jump")
            return True
        return False

    def _record_technique(self, kind: str, cell: Cell | None = None) -> None:
        player = self.player
        self.used_techniques.add(kind)
        self.events.append(kind)
        length = hypot(player.vx, player.vy)
        direction = player.vx / length, player.vy / length
        if cell is None:
            self.feedback.append(FeedbackCue(kind, player.x + player.w / 2, player.y + player.h / 2, *direction))
        else:
            self._tile_feedback(kind, cell, direction)

    def _can_climb(self, held: Collection[str]) -> bool:
        player = self.player
        return bool("grab" in held and player.wall and player.energy and not self._direction_lock_ticks)

    def _climb(self, vertical: int) -> None:
        player = self.player
        player.facing = player.wall
        player.vx = 0.0
        player.vy = vertical * CLIMB_SPEED
        if not self.assist:
            player.energy = max(0, player.energy - (3 if vertical < 0 else 1))
        player.state = "climb" if player.energy else "air"
        self._can_cut_jump = False
        self._apply_velocity()

    def _apply_velocity(self, *, corner_direction: int = 0) -> tuple[bool, bool, bool]:
        player = self.player
        blocked_x = self._move_x(player.vx * DT)
        blocked_y, jet = self._move_y(player.vy * DT, corner_direction=corner_direction)
        if blocked_x:
            player.vx = 0.0
        if jet:
            player.vy = -JET_LAUNCH_SPEED
            self._can_cut_jump = False
            self.jump_flash_ticks = 8
            self.events.append("jet")
        elif blocked_y:
            player.vy = 0.0
        return blocked_x, blocked_y, jet

    def _move_x(self, distance: float) -> bool:
        player = self.player
        desired = player.x + distance
        target = min(max(0.0, desired), self._pixel_width - player.w)
        if distance > 0:
            for tile_x, _ in self._solid_tiles(
                player.x + player.w, player.y, target + player.w, player.y + player.h,
                hard_only=bool(self.dash_ticks),
            ):
                target = min(target, tile_x - player.w)
            self._break_in_sweep(player.x + player.w, player.y, target + player.w, player.y + player.h)
        elif distance < 0:
            for tile_x, _ in self._solid_tiles(
                target, player.y, player.x, player.y + player.h, hard_only=bool(self.dash_ticks)
            ):
                target = max(target, tile_x + TILE_SIZE)
            self._break_in_sweep(target, player.y, player.x, player.y + player.h)
        player.x = target
        return target != desired

    def _move_y(self, distance: float, *, corner_direction: int = 0) -> tuple[bool, bool]:
        player = self.player
        desired = player.y + distance
        target = max(0.0, desired)
        jet = False
        if distance > 0:
            for _, tile_y in self._solid_tiles(
                player.x, player.y + player.h, player.x + player.w, target + player.h,
                hard_only=bool(self.dash_ticks),
            ):
                target = min(target, tile_y - player.h)
            jet_surface = self._crossed_jet(player.y + player.h, target + player.h)
            if jet_surface is not None:
                target = jet_surface - player.h
                jet = True
            self._break_in_sweep(player.x, player.y + player.h, player.x + player.w, target + player.h)
        elif distance < 0:
            for _, tile_y in self._solid_tiles(
                player.x, target, player.x + player.w, player.y, hard_only=bool(self.dash_ticks)
            ):
                target = max(target, tile_y + TILE_SIZE)
            if corner_direction and 0 <= desired < target and self._clear_jump_corner(desired, corner_direction):
                target = desired
            self._break_in_sweep(player.x, target, player.x + player.w, player.y)
        player.y = target
        return target != desired or jet, jet

    def _clear_jump_corner(self, target_y: float, direction: int) -> bool:
        player = self.player
        for distance in range(1, CORNER_CLEARANCE + 1):
            shifted_x = player.x + direction * distance
            if shifted_x < 0 or shifted_x + player.w > self._pixel_width:
                break

            left = min(player.x, shifted_x)
            right = max(player.x, shifted_x) + player.w
            sideways = self._solid_tiles(left, player.y, right, player.y + player.h)
            ascent = self._solid_tiles(shifted_x, target_y, shifted_x + player.w, player.y)
            if next(sideways, None) is None and next(ascent, None) is None:
                player.x = shifted_x
                return True
        return False

    def _crossed_jet(self, start: float, end: float) -> int | None:
        player = self.player
        return min((
            row * TILE_SIZE + JET_SURFACE_OFFSET
            for column, row in self._jets
            if start <= row * TILE_SIZE + JET_SURFACE_OFFSET <= end
            and player.x < (column + 1) * TILE_SIZE and player.x + player.w > column * TILE_SIZE
        ), default=None)

    def _break_in_sweep(self, left: float, top: float, right: float, bottom: float) -> None:
        if not self.dash_ticks:
            return

        for column, row in self._cells(left, top, right, bottom):
            cell = column, row
            if self.tiles[row][column] == "%" and cell not in self.broken:
                self.broken.add(cell)
                self.events.append("break")
                self._tile_feedback("break", cell, self._dash_direction)

    def _tile_feedback(self, kind: str, cell: Cell, direction: tuple[float, float] = (0.0, 0.0)) -> None:
        column, row = cell
        self.feedback.append(FeedbackCue(kind, (column + 0.5) * TILE_SIZE,
                                         (row + 0.5) * TILE_SIZE, *direction))

    def _solid_tiles(
        self, left: float, top: float, right: float, bottom: float, *, hard_only: bool = False
    ) -> Iterator[tuple[int, int]]:
        for column, row in self._cells(left, top, right, bottom):
            tile = self.tiles[row][column]
            if tile == "#" or (tile == "%" and not hard_only and (column, row) not in self.broken):
                yield column * TILE_SIZE, row * TILE_SIZE

    def _cells(self, left: float, top: float, right: float, bottom: float) -> Iterator[Cell]:
        if left >= right or top >= bottom:
            return

        columns = range(max(0, floor(left / TILE_SIZE)), min(self.width, ceil(right / TILE_SIZE)))
        rows = range(max(0, floor(top / TILE_SIZE)), min(self.height, ceil(bottom / TILE_SIZE)))
        for row in rows:
            for column in columns:
                yield column, row

    def _update_contacts(self, preferred_wall: int) -> None:
        player = self.player
        bottom = player.y + player.h
        floor_tiles = self._solid_tiles(player.x, bottom, player.x + player.w, bottom + GROUND_PROBE)
        player.grounded = next(floor_tiles, None) is not None
        player.wall = self._wall_at(preferred_wall, WALL_REACH)

    def _wall_at(self, preferred_wall: int, reach: float) -> int:
        player = self.player
        left, right = player.x, player.x + player.w
        top, bottom = player.y, player.y + player.h
        left_wall = left <= reach or next(
            self._solid_tiles(left - reach, top + 1, left, bottom - 1), None
        ) is not None
        right_wall = right >= self._pixel_width - reach or next(
            self._solid_tiles(right, top + 1, right + reach, bottom - 1), None
        ) is not None
        if right_wall and left_wall:
            return preferred_wall
        return int(right_wall) - int(left_wall)

    def _check_room_triggers(self, interaction: Interaction | None) -> None:
        player = self.player
        touched_spike = any(
            self._overlaps(x + 1, y + 2, TILE_SIZE - 2, TILE_SIZE - 2)
            for x, y in self._hazards
        )
        if player.y >= self._pixel_height or touched_spike:
            self.death_pose = DeathPose(player.x, player.y, player.facing)
            self.deaths += 1
            self._respawn()
            self.flash_ticks = 18
            self.events.append("death")
            return

        self._check_relays()
        for cell in self._touched_cells(self._fragments):
            if cell not in self.fragments:
                self.fragments.add(cell)
                self.events.append("fragment")
                self._tile_feedback("fragment", cell)

        for kind, cells in self.pickup_positions.items():
            collected = self.collected_pickups[kind]
            for cell in self._touched_cells(cells):
                if cell not in collected:
                    collected.add(cell)
                    self.events.append(kind)
                    self._tile_feedback(kind, cell)

        touching_beacon = self._overlaps(*self._beacon, TILE_SIZE, TILE_SIZE)
        if touching_beacon and self.required_techniques <= self.used_techniques:
            self.won = True
            self.events.append("win")
            self._tile_feedback("win", (self._beacon[0] // TILE_SIZE, self._beacon[1] // TILE_SIZE))
        else:
            if touching_beacon and not self._touching_beacon:
                self.events.append("beacon_locked")
            self._finish_interaction(interaction)
        self._touching_beacon = touching_beacon

    def _check_relays(self) -> None:
        touching = set(self._touched_cells(self._relays))
        for cell in touching - self._relays_touching:
            if self.relay_ready(*cell):
                self._relay_ready_at[cell] = self.elapsed_ticks + RELAY_REGEN_TICKS
                self.player._dash_charge = True
                self.player._dash_cooldown = 0
                self.player.energy = MAX_ENERGY
                self._relay_refreshed_dash = bool(self.dash_ticks)
                self.events.append("recharge")
                self._tile_feedback("recharge", cell)
        self._relays_touching = touching

    def _interaction_target(self) -> Interaction | None:
        for action, cells in (("secret", self._secrets), ("log", self._logs), ("echo", self._echoes)):
            cell = self._nearest_interaction(cells)
            if cell is not None:
                return action, cell
        return None

    def _finish_interaction(self, target: Interaction | None, *, age: bool = True) -> None:
        if not self.interact_buffer_ticks:
            return

        target = target or self._interaction_target()
        if target is not None:
            action, cell = target
            self.interact_buffer_ticks = 0
            self.events.append(action)
            if action == "secret":
                self._tile_feedback(action, cell)
            elif action == "echo":
                self.echo_ticks = ECHO_TICKS
                self.echo_at = cell
        elif age:
            self.interact_buffer_ticks -= 1

    def _nearest_interaction(self, cells: Collection[Cell], *, padding: int = INTERACT_REACH) -> Cell | None:
        center_x = self.player.x + self.player.w / 2
        center_y = self.player.y + self.player.h / 2

        def distance(cell: Cell) -> tuple[float, int, int]:
            column, row = cell
            dx = (column + 0.5) * TILE_SIZE - center_x
            dy = (row + 0.5) * TILE_SIZE - center_y
            return dx * dx + dy * dy, row, column

        return min(self._touched_cells(cells, padding=padding), key=distance, default=None)

    def _touched_cells(self, cells: Collection[Cell], *, padding: int = 0) -> Iterator[Cell]:
        size = TILE_SIZE + 2 * padding
        for column, row in cells:
            if self._overlaps(column * TILE_SIZE - padding, row * TILE_SIZE - padding, size, size):
                yield column, row

    def _overlaps(self, x: float, y: float, width: float, height: float) -> bool:
        player = self.player
        return (
            player.x < x + width and player.x + player.w > x
            and player.y < y + height and player.y + player.h > y
        )


def _approach(value: float, target: float, distance: float) -> float:
    if value < target:
        return min(value + distance, target)
    return max(value - distance, target)


def _axis(held: Collection[str], directions: tuple[str, str],
          fallback: Collection[str] = ()) -> int:
    negative, positive = directions
    effective = held if negative in held or positive in held else fallback
    return int(positive in effective) - int(negative in effective)
