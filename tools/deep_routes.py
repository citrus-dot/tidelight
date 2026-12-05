"""Held inputs for the deep dives, edge entrances, and off-route pickups."""

from tools.campaign_routes import Route


_LIP_CROSSINGS: Route = ((34, "right"), (15, "right jump"), (10, "right jump dash"),
                        (31, "right"), (15, "right jump"), (10, "right jump dash"))
_STILL_WALL_START: Route = ((15, "right"), (14, "right jump"), (1, "right"), (1, "jump"),
                           (26, "right jump"), (1, "right"), (1, "jump"))
_SHEAR_LOWER_TURN: Route = ((5, "left down dash"), (24, "left jump"), (10, "left jump dash"),
                           (60, "left"), (10, "up dash"), (35, "right jump"))
_SHEAR_UPPER_GATE: Route = ((23, "right"), (10, "right jump"), (10, "right jump dash"), (60, "right"))
_FLOOD_CURRENT: Route = ((46, "right"), (46, ""))
_POCKET_LEDGE: Route = ((36, "right"), (12, "right dash"), (10, "right"),
                       (10, "right dash"), (23, "right"), (34, "right jump"))


# Stay in the current longer, take the roof catwalk, then brake over the open grate.
FLOOD_UPPER_ROUTE: Route = ((46, "right"), (56, ""), (10, "right up dash"), (36, "right"),
                            (35, "right jump"), (14, "right"), (18, ""), (20, "right"))


DEEP_ROUTES: dict[str, Route] = {
    # Step off both lips before jumping. The first tray catches early attempts.
    "lip-work": _LIP_CROSSINGS + ((50, "right"),),
    # Briefly release the stick at each takeoff. Steer back toward the same wall after it.
    "still-wall": _STILL_WALL_START + ((21, "right jump"), (1, "right"), (1, "jump"),
                                      (30, "right jump"), (90, "right")),
    # Finish the grounded horizontal dash before jumping, then release from the rig.
    "keel-arc": ((14, "right"), (10, "right dash"), (30, "right jump"), (6, "right"),
                 (12, "right dash"), (10, "right"), (10, "right dash"), (65, "right")),
    # Wave through the lower shear gate, rebound to the shelf and attack the upper gate.
    "shear-garden": ((36, "left"),) + _SHEAR_LOWER_TURN + _SHEAR_UPPER_GATE,
    # Leave the current platform late, cross the relay, and duck the roof with a second dash.
    "flood-knot": _FLOOD_CURRENT + ((56, "right"), (15, "right jump"), (10, "right jump dash"),
                                   (4, "right"), (10, "right dash"), (65, "right")),
    # Recover the core after the rebound, then drop below the canopy before dashing right.
    "abyss-crown": ((34, "left"), (15, "left jump"), (10, "left jump dash"), (26, ""),
                    (12, "left dash"), (10, "left"), (10, "left dash"), (38, "left"),
                    (10, "up dash"), (35, "right jump"), (44, "right"), (10, "right dash"), (40, "right")),
    # Super, wave, rebound, then make a second dash through the upper return collar.
    "hadal-engine": ((14, "right"), (10, "right dash"), (30, "right jump"), (36, "right"),
                     (5, "right down dash"), (14, "right jump"), (10, "right jump dash"),
                     (42, "right"), (10, "up dash"), (38, "left jump"), (10, "left"),
                     (15, "left jump"), (10, "left jump dash"), (60, "left")),
    "dry-dock": ((15, "right"), (28, "right jump"), (1, "right"), (15, "right jump"),
                 (10, "right jump dash"), (19, "right"), (34, "right jump"), (60, "right")),
    "blind-pocket": _POCKET_LEDGE + ((35, "right"),),
}


DEEP_SECRET_ROUTES: dict[str, Route] = {
    "hyper-lock": ((19, "left"), (10, "up dash"), (28, "right jump"), (1, "right interact")),
    "flood-knot": _FLOOD_CURRENT + ((104, "right"), (1, "right interact")),
}


DEEP_PICKUP_ROUTES: dict[str, Route] = {
    "lip-work": _LIP_CROSSINGS + ((22, ""), (18, "jump"), (50, "right")),
    "still-wall": _STILL_WALL_START + ((25, "left jump"), (22, ""), (34, "right jump"), (1, "right"),
                                      (1, "jump"), (26, "right jump"), (1, "right"), (1, "jump"),
                                      (30, "right jump"), (85, "right")),
    "shear-garden": (((7, "right"), (8, ""), (15, "jump"), (25, ""), (42, "left"))
                     + _SHEAR_LOWER_TURN + _SHEAR_UPPER_GATE),
    "abyss-crown": DEEP_ROUTES["abyss-crown"],
    "dry-dock": DEEP_ROUTES["dry-dock"],
    "blind-pocket": _POCKET_LEDGE + ((23, "left"), (70, "right")),
}
