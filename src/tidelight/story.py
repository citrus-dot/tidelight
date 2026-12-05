"""Original room briefings and recovered recordings for the TideLight campaign."""

from dataclasses import dataclass


Dialogue = tuple[tuple[str, str], ...]

CHAPTERS = ("The Unanswered Call", "Below the Pressure Line", "A Light for the Lost")
CHART_LABELS = (*CHAPTERS, "Side channels", "Pressure drills", "Deep drills", "Hadal trials", "Unmarked returns")
CHAPTER_SUBTITLES = ("01 / SHORE STATION", "02 / PRESSURE PLANT", "03 / LISTENING ARRAY")

PASSAGE_DIALOGUE: dict[str, Dialogue] = {
    "vent": (
        ("CONTROL", "Wet receiver ahead. Still live."),
        ("KEEL-7", "I'll follow it below."),
    ),
    "vault": (
        ("ARCHIVE", "The call used a KEEL service voice."),
        ("KEEL-7", "Then who knocked three times?"),
    ),
    "beacon": (
        ("ARCHIVE", "Names loaded. Beacon ready."),
        ("KEEL-7", "Read them. Keep the line open."),
    ),
}


@dataclass(frozen=True, slots=True)
class ArchiveItem:
    kind: str
    title: str
    note: str


@dataclass(frozen=True, slots=True)
class RoomSpec:
    id: str
    title: str
    subtitle: str
    chapter: int
    hint: str
    briefing: Dialogue = ()
    terminal: Dialogue = ()
    branch: str = ""
    secret: bool = False
    advanced: bool = False
    track: str = "pressure"
    items: tuple[ArchiveItem, ...] = ()
    layout_revision: int = 1

    @property
    def optional(self) -> bool:
        return self.secret or self.advanced


ORIGINAL_ROOMS = (
    RoomSpec(
        "dock", "Quiet Dock", "CH. 1 / THE UNANSWERED CALL", 1,
        "Hold jump to reach the loading deck.",
        (
            ("SURFACE CONTROL", "TideLight went dark eleven years ago. It sent a distress call at slack tide."),
            ("KEEL-7", "Replay it. That's my voice. I was built last winter."),
            ("SURFACE CONTROL", "Hold your reply. Find the source inside the station."),
        ),
        (("DOCK RECORDER", "Final launch. Crew aboard: zero. Cargo sealed: 42 minutes of voices."),),
    ),
    RoomSpec(
        "intake", "Cold Intake", "CH. 1 / THE UNANSWERED CALL", 1,
        "Jump at the stripe, then dash across the gap.",
        terminal=(("INTAKE LOG", "I heard name, breath, name from the wet receiver. Eleven seconds later the roof aerial sent the same roll call."),),
    ),
    RoomSpec(
        "plenum", "Antenna Plenum", "CH. 1 / THE UNANSWERED CALL", 1,
        "Jump to push off a wall. Hold grab to climb.",
        terminal=(("MARA VALE", "The roof aerial only reached shore. I bolted a receiver below the antenna to hear through the ridge."),),
    ),
    RoomSpec(
        "service", "Blind Service", "CH. 1 / THE UNANSWERED CALL", 1,
        "Break the seal. Use the lit island in the trench.",
        terminal=(("MAINTENANCE TAPE", "The little lamp behind the patch marks our bypass. We ran the spare return line beneath it."),),
        branch="annex",
        layout_revision=2,
    ),
    RoomSpec(
        "vent", "Exhaust Deck", "CH. 2 / BELOW THE PRESSURE LINE", 2,
        "Drop onto a jet. Aim for the lit rim.",
        (
            ("KEEL-7", "The crew line is quiet. The return channel is full of breath."),
            ("SURFACE CONTROL", "TideLight was built to hear crews under rock. Follow the wet receiver."),
        ),
        (("VENT CONTROL", "Each falling tide turns the rotor. Each turn buys the recorder eleven seconds."),),
        layout_revision=2,
    ),
    RoomSpec(
        "upwell", "Upwelling Well", "CH. 2 / BELOW THE PRESSURE LINE", 2,
        "Let the flow lift you. Jump from the first ledge.",
        terminal=(("DIVE REPORT", "Pumps idle. At slack tide we heard three taps through the pipe. Everybody put their tools down."),),
        layout_revision=2,
    ),
    RoomSpec(
        "grid", "Relay Grid", "CH. 2 / BELOW THE PRESSURE LINE", 2,
        "Dash through amber, then dash again.",
        terminal=(("ROUTING TABLE", "Recipient changed from SHORE to EVERY RECEIVER. Override signed M. Vale."),),
        layout_revision=2,
    ),
    RoomSpec(
        "turbine", "Turbine Crossing", "CH. 2 / BELOW THE PRESSURE LINE", 2,
        "Jet to amber. Ride the flow, then break the seal.",
        terminal=(("MARA VALE", "Shore cut power. I spent my last turn of the rotor leaving the reply circuit open."),),
        layout_revision=2,
    ),
    RoomSpec(
        "vault", "Blackbox Vault", "CH. 3 / A LIGHT FOR THE LOST", 3,
        "Ride the shaft. Drop below the lit bulkhead.",
        (
            ("ARCHIVE", "Distress packet assembled from watch changes. Reading voice: KEEL service profile."),
            ("KEEL-7", "That explains my voice. Who knocked three times?"),
            ("ARCHIVE", "Uncatalogued reply. Source: far side of the ridge."),
        ),
        terminal=(("MARA VALE", "Three taps, twice, on the spare wire. The lamp above the well leads to the old listening gallery."),),
        branch="observatory",
        layout_revision=2,
    ),
    RoomSpec(
        "breakwater", "Breakwater", "CH. 3 / A LIGHT FOR THE LOST", 3,
        "Jet to amber. Break the seal. Jump from the lamp.",
        terminal=(("OUTER MICROPHONE", "One hull settled beyond the ridge when the tide turned. The knock came through the rock."),),
        layout_revision=2,
    ),
    RoomSpec(
        "spire", "Antenna Spire", "CH. 3 / A LIGHT FOR THE LOST", 3,
        "Climb left. Use the right shelf. Jump back left.",
        terminal=(("SURFACE CONTROL", "We hear you now. There is a gap after the last name. Leave it clear."),),
        layout_revision=2,
    ),
    RoomSpec(
        "beacon", "Last Beacon", "CH. 3 / A LIGHT FOR THE LOST", 3,
        "Break the low seal. Jump left to the upper return.",
        (
            ("ARCHIVE", "Beacon ready. Stored voices: all watches, all names."),
            ("KEEL-7", "Read the names. I'll keep the return line open."),
        ),
        (("BEACON MANIFOLD", "The two return leads complete a receiver circuit. Leave one beat for the reply."),),
        layout_revision=2,
    ),
    RoomSpec(
        "annex", "Cable Annex", "HIDDEN RELAY / SERVICE", 1,
        "Open both seals to trace the return.",
        (
            ("FIELD NOTE", "I spliced the spare return lead into the kettle timer. The pilot lamp still works."),
            ("CABLE TESTER", "Timer passed inspection. Tea awaits shore power."),
        ),
        terminal=(("ANNEX KEY", "NEREID. Written by hand under the plug. Address retained through power loss."),),
        secret=True,
    ),
    RoomSpec(
        "observatory", "Listening Gallery", "HIDDEN RELAY / OBSERVATORY", 3,
        "Ride the well. Look above the left rail.",
        (
            ("GALLERY RECORDER", "Practice hydrophone, upper left catwalk. Three taps used to mean somebody was still on watch."),
            ("KEEL-7", "Plug in the second lead. Leave the practice set where it is."),
        ),
        terminal=(("LISTENING DRUM", "First reply: snapping shrimp. Second reply waited through the gap, then knocked three times."),),
        secret=True,
    ),
    RoomSpec(
        "overpressure", "Overpressure", "BONUS TRIAL / FULL THROTTLE", 3,
        "Chain dashes. Catch the island lamp.",
        (("TRAINING ARCHIVE", "Drill at half tide. Set the pressure low. If the lever sticks, log your time anyway."),),
        terminal=(("TECH'S NOTE", "Island lamp: working. Lever: stuck. Best time: ask on the surface."),),
        secret=True,
    ),
    RoomSpec(
        "hyper-lock", "Rake Lock", "PRESSURE COURSE / HYPER DASH", 1,
        "Dash down-forward on the deck, then jump.",
        (
            ("RIG INSTRUCTOR", "Hyper dash. On the flat deck, aim down and forward and dash. Jump as the dash meets the deck."),
            ("RIG INSTRUCTOR", "Try it at the first stripe. Repeat at the deck lamp and carry the warm wake under the rail."),
        ),
        branch="dry-dock",
        advanced=True,
    ),
    RoomSpec(
        "wave-tank", "Skim Basin", "PRESSURE COURSE / WAVE DASH", 2,
        "Dash into a landing, jump, then dash again.",
        (
            ("RIG INSTRUCTOR", "Wave dash. Leave the deck, then dash down and forward onto the next plate. Jump just before you touch it, or as you land."),
            ("KEEL-7", "I'll skim the broad tray, then the lower one. The second wave charge can punch through the seal."),
        ),
        advanced=True,
    ),
    RoomSpec(
        "bounce-shaft", "Lift Shaft", "PRESSURE COURSE / WALL BOUNCE", 2,
        "Dash straight up beside a wall, then jump.",
        (
            ("RIG INSTRUCTOR", "Wall bounce. Brush the bulkhead and dash straight up. While you're rising, jump and hold to climb higher."),
            ("KEEL-7", "Left wall to the middle deck. Then the right wall to the high landing."),
        ),
        advanced=True,
    ),
    RoomSpec(
        "surge-lock", "Surge Lock", "PRESSURE COURSE / LIVE TEST", 3,
        "Stamp all three moves before the beacon.",
        (
            ("RIG INSTRUCTOR", "The beacon arms once all three movement traces register in one run. A restart clears the traces."),
            ("KEEL-7", "Hyper right. Skim back left onto the lit tray. At the last wall, let the up dash rise before bouncing out."),
        ),
        advanced=True,
    ),
)

EXPEDITION = (
    RoomSpec(
        "lip-work", "Lip Works", "DEEP DRILLS / COYOTE JUMP", 1,
        "Run off the lip. Jump just after leaving it.",
        (
            ("RIG INSTRUCTOR", "A coyote jump begins just past the edge. Run off the plate, then jump before the drive drops."),
            ("KEEL-7", "Late enough to clear the edge, early enough to ride the last bit of thrust."),
        ),
        advanced=True, track="deep",
        items=(ArchiveItem("relic", "Lip Gauge", "A brass gauge shows how far a loaded work rig travels beyond a deck plate."),),
    ),
    RoomSpec(
        "still-wall", "Stillwall", "DEEP DRILLS / NEUTRAL JUMP", 2,
        "Let go of the direction, jump, then steer back.",
        (
            ("RIG INSTRUCTOR", "Neutral jump. Beside a wall, release both sideways directions and grab, then jump."),
            ("RIG INSTRUCTOR", "Once the suit lifts away, steer back to the wall. Repeat to climb without spending grip."),
        ),
        advanced=True, track="deep",
        items=(ArchiveItem("memo", "Wall Chalk", "Mara scratched WAIT, JUMP, RETURN into the inside of her tool case."),),
    ),
    RoomSpec(
        "keel-arc", "Keel Arc", "DEEP DRILLS / SUPER AND CHARGE", 2,
        "Flat dash, then jump. Charge at the marked rig.",
        (
            ("RIG INSTRUCTOR", "Super dash. Start on a deck, dash level and jump during the burst to carry a higher arc."),
            ("KEEL-7", "The launcher works differently. At the charge rig, hold Dash until its lamps fill, then release toward the route."),
        ),
        advanced=True, track="deep",
    ),
    RoomSpec(
        "shear-garden", "Shear Garden", "HADAL TRIALS / FEEDER", 2,
        "Wave below. Bounce up to the high seal.",
        (("RIG INSTRUCTOR", "Read the next opening while the drive is still carrying you through this one."),),
        advanced=True, track="hadal",
        items=(ArchiveItem("relic", "Current Needle", "This sensor kept turning after shore cut the platform motors."),),
        layout_revision=2,
    ),
    RoomSpec(
        "flood-knot", "Flood Knot", "HADAL TRIALS / FEEDER", 3,
        "Choose the low seal or the roof vent.",
        (("KEEL-7", "One return lead doubles back. Look for a mark where the station drawing ends."),),
        branch="blind-pocket", advanced=True, track="hadal", layout_revision=2,
    ),
    RoomSpec(
        "abyss-crown", "Abyss Crown", "HADAL TRIALS / BLACK SEAL", 3,
        "Charge across the basin. Drop below the canopy.",
        (("KEEL-7", "Both seal cores accepted. Let's see where the crew ran when the lower walkways flooded."),),
        advanced=True, track="hadal",
        items=(ArchiveItem("core", "Crown Resonator", "It holds the last rehearsal of the beacon's six-part call."),),
        layout_revision=2,
    ),
    RoomSpec(
        "hadal-engine", "Hadal Engine", "HADAL TRIALS / BLACK SEAL", 3,
        "Bounce off the far wall. Turn back to the seal.",
        (("ARCHIVE", "Super to the transfer deck. Wave to the wall. The last seal is back on the left."),),
        advanced=True, track="hadal", layout_revision=2,
    ),
    RoomSpec(
        "dry-dock", "Dry Dock", "HIDDEN RETURN / SERVICE SEAL", 1,
        "Inspect the maintenance deck and the stacks beneath it.",
        (("SEALED LOG", "The service crew signed the first core out to the little dock above the test rail."),),
        secret=True, track="archive",
        items=(
            ArchiveItem("memo", "Service Ledger", "The two cores were kept on opposite return leads so one flood couldn't take both."),
            ArchiveItem("core", "Service Seal Core", "One half of the lock that guards the deepest test rooms."),
        ),
    ),
    RoomSpec(
        "blind-pocket", "Blind Pocket", "HIDDEN RETURN / TIDE SEAL", 3,
        "Follow the unpowered lamps to the second seal.",
        (("KEEL-7", "A blind spot on every chart. Someone still bothered to put footlights in."),),
        secret=True, track="archive",
        items=(
            ArchiveItem("memo", "Six Seat Tags", "They cut six marks where the light reached the far side of the rock."),
            ArchiveItem("core", "Tide Seal Core", "The far return lead still answers when this core warms up."),
        ),
    ),
)

ROOMS = (*ORIGINAL_ROOMS, *EXPEDITION)
CHART_ROWS = (
    *(tuple(room for room in ROOMS if not room.optional and room.chapter == chapter)
      for chapter in range(1, len(CHAPTERS) + 1)),
    tuple(room for room in ORIGINAL_ROOMS if room.secret),
    *(tuple(room for room in ROOMS if room.advanced and room.track == track)
      for track in ("pressure", "deep", "hadal")),
    tuple(room for room in EXPEDITION if room.secret),
)

ENDING: Dialogue = (
    ("SURFACE CONTROL", "We received the whole roll call. The signal is clear."),
    ("KEEL-7", "Leave a beat after the last name. Someone may need the time."),
)

HIDDEN_ENDING: Dialogue = ENDING + (
    ("NEREID-3", "Your names made it through the ridge. There are six of us."),
    ("KEEL-7", "Six received. Leave your lamp on. We are coming."),
)
