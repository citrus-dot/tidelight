"""Authored presentation links between TideLight's unchanged gameplay rooms."""

from dataclasses import dataclass
from itertools import pairwise
from math import hypot
from typing import Literal


Point = tuple[float, float]
Direction = Literal["east", "west", "up", "down"]
PassageKind = Literal["room", "chapter", "secret"]
PassageStyle = Literal["tunnel", "shaft", "airlock", "baffle", "hidden"]
ROOM_WIDTH = 320
ROOM_HEIGHT = 180


@dataclass(frozen=True, slots=True)
class PassageLink:
    source: str
    target: str
    kind: PassageKind
    direction: Direction
    style: PassageStyle
    length: int
    label: str
    caption: str

    @property
    def axis(self) -> Literal["x", "y"]:
        return "x" if self.direction in ("east", "west") else "y"

    @property
    def sign(self) -> int:
        return 1 if self.direction in ("east", "down") else -1


@dataclass(frozen=True, slots=True)
class PassagePath:
    source_origin: Point
    target_origin: Point
    points: tuple[Point, Point, Point, Point]

    @property
    def source_port(self) -> Point:
        return self.points[1]

    @property
    def target_port(self) -> Point:
        return self.points[2]

    def sample(self, progress: float) -> Point:
        """Travel at a consistent rate through both rooms and the intervening passage."""
        segments = tuple(pairwise(self.points))
        lengths = tuple(hypot(end[0] - start[0], end[1] - start[1]) for start, end in segments)
        distance = max(0.0, min(1.0, progress)) * sum(lengths)
        for (start, end), length in zip(segments, lengths, strict=True):
            if length and distance <= length:
                position = distance / length
                return start[0] + (end[0] - start[0]) * position, start[1] + (end[1] - start[1]) * position
            distance -= length
        return self.points[-1]


def passage_path(link: PassageLink, source_center: Point, target_center: Point) -> PassagePath:
    """Join two live drone centres in a shared strip, with both room sprites unwarped."""
    source_x, source_y = source_center
    target_x, target_y = target_center
    if link.axis == "x":
        offset_x = link.sign * (ROOM_WIDTH + link.length)
        offset_y = source_y - target_y
        source_port = (float(ROOM_WIDTH) if link.sign > 0 else 0.0, source_y)
        target_port = (source_port[0] + link.sign * link.length, source_y)
    else:
        offset_x = source_x - target_x
        offset_y = link.sign * (ROOM_HEIGHT + link.length)
        source_port = (source_x, float(ROOM_HEIGHT) if link.sign > 0 else 0.0)
        target_port = (source_x, source_port[1] + link.sign * link.length)

    target = offset_x + target_x, offset_y + target_y
    return PassagePath((0.0, 0.0), (offset_x, offset_y), (source_center, source_port, target_port, target))


# The spire is entered from the right, while the pressure course and service
# decks mostly run left to right. High gallery exits feed a separate shaft.
PASSAGE_LINKS = (
    PassageLink("dock", "intake", "room", "east", "tunnel", 56, "Dock transfer",
                "Follow the loading rails to the old intake."),
    PassageLink("intake", "plenum", "room", "east", "tunnel", 64, "Intake crossover",
                "The dry side of the intake carries the receiver cable."),
    PassageLink("plenum", "service", "room", "up", "shaft", 64, "Receiver lift",
                "The aerial riser reaches the service deck."),
    PassageLink("service", "vent", "chapter", "east", "airlock", 120, "Pressure lock",
                "The outer bulkhead seals before the exhaust gate opens."),
    PassageLink("vent", "upwell", "room", "east", "tunnel", 72, "Pump gallery",
                "Follow the pipe to the upwelling well."),
    PassageLink("upwell", "grid", "room", "up", "shaft", 64, "Relay riser",
                "The upper valve opens into the relay grid."),
    PassageLink("grid", "turbine", "room", "east", "tunnel", 64, "Rotor conduit",
                "The power feed runs between the relay and the rotor."),
    PassageLink("turbine", "vault", "chapter", "east", "baffle", 132, "Acoustic lock",
                "The baffles quiet the plant before the archive listens."),
    PassageLink("vault", "breakwater", "room", "east", "tunnel", 72, "Ridge passage",
                "The return cable leaves the vault beneath the ridge."),
    PassageLink("breakwater", "spire", "room", "up", "shaft", 64, "Antenna service shaft",
                "The exterior lift reaches the right landing of the spire."),
    PassageLink("spire", "beacon", "room", "up", "shaft", 72, "Beacon riser",
                "The left outlet leads up to the final receiver."),
    PassageLink("hyper-lock", "wave-tank", "room", "east", "tunnel", 56, "Skim approach",
                "The low deck opens onto the practice trays."),
    PassageLink("wave-tank", "bounce-shaft", "room", "east", "tunnel", 64, "Lift approach",
                "Beyond the seal, the deck reaches the foot of the shaft."),
    PassageLink("bounce-shaft", "surge-lock", "room", "up", "shaft", 72, "Surge lift",
                "The high landing connects to the live-test bulkhead."),
    PassageLink("surge-lock", "lip-work", "room", "down", "shaft", 80, "Deep drills lift",
                "The second training circuit lies below the surge deck."),
    PassageLink("lip-work", "still-wall", "room", "east", "tunnel", 64, "Stillwall gallery",
                "The deck rail crosses into the neutral-jump bay."),
    PassageLink("still-wall", "keel-arc", "room", "up", "shaft", 64, "Launch rig access",
                "The high landing opens onto the launch rig's service lift."),
    PassageLink("keel-arc", "shear-garden", "room", "down", "shaft", 80, "Hadal feeder lift",
                "The lower gate opens at the far end of the shear garden."),
    PassageLink("shear-garden", "flood-knot", "room", "up", "shaft", 64, "Flood bypass",
                "The feed line climbs above the flooded intersection."),
    PassageLink("flood-knot", "abyss-crown", "room", "down", "airlock", 88, "Black seal descent",
                "Both seal cores let the lower lock cycle."),
    PassageLink("abyss-crown", "hadal-engine", "room", "up", "shaft", 72, "Engine lift",
                "The last lift rises to the crew's listening circuit."),
    PassageLink("service", "annex", "secret", "down", "hidden", 64, "Cable bypass",
                "The patched hatch drops onto the annex line."),
    PassageLink("annex", "service", "secret", "up", "hidden", 64, "Service return",
                "The bypass brings the drone back to the patched hatch."),
    PassageLink("vault", "observatory", "secret", "up", "hidden", 72, "Spare receiver shaft",
                "A line above the well leads to the listening gallery."),
    PassageLink("observatory", "vault", "secret", "down", "hidden", 72, "Vault return",
                "Follow the spare wire back to the opening above the well."),
    PassageLink("hyper-lock", "dry-dock", "secret", "up", "hidden", 64, "Dry Dock hatch",
                "The little hatch above the test rail reaches the sealed dock."),
    PassageLink("dry-dock", "hyper-lock", "secret", "down", "hidden", 64, "Test rail return",
                "The service lift returns to the hatch above the rail."),
    PassageLink("flood-knot", "blind-pocket", "secret", "east", "hidden", 64, "Unpowered return",
                "The footlights trace a short bypass outside the station chart."),
    PassageLink("blind-pocket", "flood-knot", "secret", "west", "hidden", 64, "Flood Knot return",
                "The footlights lead back to the unmarked door."),
)

_LINKS = {(link.source, link.target): link for link in PASSAGE_LINKS}


def passage_link(source: str, target: str) -> PassageLink | None:
    """Find a directly connected route. Chart travel has no authored passage."""
    return _LINKS.get((source, target))
