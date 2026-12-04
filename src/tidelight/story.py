"""Original room briefings and recovered recordings for the TideLight campaign."""

from dataclasses import dataclass


Dialogue = tuple[tuple[str, str], ...]

CHAPTERS = ("The Unanswered Call", "Below the Pressure Line", "A Light for the Lost")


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


ROOMS = (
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
        "Dash through the seal. Check the small lamp.",
        terminal=(("MAINTENANCE TAPE", "The little lamp behind the patch marks our bypass. We ran the spare return line beneath it."),),
        branch="annex",
    ),
    RoomSpec(
        "vent", "Exhaust Deck", "CH. 2 / BELOW THE PRESSURE LINE", 2,
        "Drop onto the jets. Aim for the lit rim.",
        (
            ("KEEL-7", "The crew line is quiet. The return channel is full of breath."),
            ("SURFACE CONTROL", "TideLight was built to hear crews under rock. Follow the wet receiver."),
        ),
        (("VENT CONTROL", "Each falling tide turns the rotor. Each turn buys the recorder eleven seconds."),),
    ),
    RoomSpec(
        "upwell", "Upwelling Well", "CH. 2 / BELOW THE PRESSURE LINE", 2,
        "Let the blue flow lift you to the ledge.",
        terminal=(("DIVE REPORT", "Pumps idle. At slack tide we heard three taps through the pipe. Everybody put their tools down."),),
    ),
    RoomSpec(
        "grid", "Relay Grid", "CH. 2 / BELOW THE PRESSURE LINE", 2,
        "Touch amber midair, then dash again.",
        terminal=(("ROUTING TABLE", "Recipient changed from SHORE to EVERY RECEIVER. Override signed M. Vale."),),
    ),
    RoomSpec(
        "turbine", "Turbine Crossing", "CH. 2 / BELOW THE PRESSURE LINE", 2,
        "Jet first. Dash through the relay.",
        terminal=(("MARA VALE", "Shore cut power. I spent my last turn of the rotor leaving the reply circuit open."),),
    ),
    RoomSpec(
        "vault", "Blackbox Vault", "CH. 3 / A LIGHT FOR THE LOST", 3,
        "Ride the shaft to the high bridge.",
        (
            ("ARCHIVE", "Distress packet assembled from watch changes. Reading voice: KEEL service profile."),
            ("KEEL-7", "That explains my voice. Who knocked three times?"),
            ("ARCHIVE", "Uncatalogued reply. Source: far side of the ridge."),
        ),
        terminal=(("MARA VALE", "Three taps, twice, on the spare wire. The lamp above the well leads to the old listening gallery."),),
        branch="observatory",
    ),
    RoomSpec(
        "breakwater", "Breakwater", "CH. 3 / A LIGHT FOR THE LOST", 3,
        "Ride the jet to the first lit step.",
        terminal=(("OUTER MICROPHONE", "One hull settled beyond the ridge when the tide turned. The knock came through the rock."),),
    ),
    RoomSpec(
        "spire", "Antenna Spire", "CH. 3 / A LIGHT FOR THE LOST", 3,
        "Grip both walls. The exit is left.",
        terminal=(("SURFACE CONTROL", "We hear you now. There is a gap after the last name. Leave it clear."),),
    ),
    RoomSpec(
        "beacon", "Last Beacon", "CH. 3 / A LIGHT FOR THE LOST", 3,
        "Cross the span. Dash through the seal.",
        (
            ("ARCHIVE", "Beacon ready. Stored voices: all watches, all names."),
            ("KEEL-7", "Read the names. I'll keep the return line open."),
        ),
        (("BEACON MANIFOLD", "The two return leads complete a receiver circuit. Leave one beat for the reply."),),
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
)

ENDING: Dialogue = (
    ("SURFACE CONTROL", "We received the whole roll call. The signal is clear."),
    ("KEEL-7", "Leave a beat after the last name. Someone may need the time."),
)

HIDDEN_ENDING: Dialogue = ENDING + (
    ("NEREID-3", "Your names made it through the ridge. There are six of us."),
    ("KEEL-7", "Six received. Leave your lamp on. We are coming."),
)
