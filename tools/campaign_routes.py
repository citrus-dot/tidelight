"""Deterministic held-action routes for TideLight's original campaign rooms.

Each block holds its actions for a fixed number of 60 Hz simulation steps.
Action presses are the difference from the preceding block's held actions.
Routes begin on a fresh room with all keys released.
"""

Route = tuple[tuple[int, str], ...]


ROUTES: dict[str, Route] = {
    # Leap onto the first loading platform, then across to the dock stairs.
    "dock": ((30, "right"), (32, "right jump"), (30, "right"), (34, "right jump"), (50, "right")),
    # Jump from the lip, then carry the dash across the open intake.
    "intake": ((27, "right"), (15, "right jump"), (10, "right jump dash"),
               (23, "right"), (28, "right jump"), (80, "right")),
    # Kick away from the wall, then turn the rising dash back into the opening.
    "plenum": ((14, "right"), (36, "right jump"), (4, "right"), (34, "right jump"),
               (2, "right"), (15, "right jump"), (10, "right up dash"), (85, "right")),
    # Break the flooded doorway, then jump over the recessed service trench.
    "service": ((48, "right"), (10, "right dash"), (24, "right"), (35, "right jump"), (70, "right")),
    # Drop onto the jets, then transfer horizontally onto the pressure deck.
    "vent": ((61, "right"), (10, "right dash"), (80, "right")),
    # Brake inside the rising column before steering onto the higher rim.
    "upwell": ((14, "right"), (35, "right jump"), (4, "right"), (44, ""), (105, "right")),
    # The relay restores a dash in midair, before the far side is reachable.
    "grid": ((30, "right"), (15, "right jump"), (10, "right jump dash"),
             (1, "right"), (10, "right dash"), (65, "right")),
    "turbine": ((59, "right"), (10, "right dash"), (2, "right"), (10, "right dash"), (120, "right")),
    # Ride the duct to the security bridge, then cross to the vault's exit.
    "vault": ((52, "right"), (42, ""), (35, "right"), (37, "right jump"), (80, "right")),
    # Cross the pressure jet and relay seal, then dash from the intermediate lip.
    "breakwater": ((56, "right"), (10, "right dash"), (11, "right"),
                   (15, "right jump"), (10, "right jump dash"), (80, "right")),
    # The outlet feeds in from the right. Climb both buttresses.
    "spire": ((14, "left"), (36, "left jump"), (9, "left"), (34, "left jump"),
              (40, "left up grab"), (17, "left"), (34, "left jump"), (44, "left up grab"), (80, "left")),
    # Chain the air relay into a second dash to breach the final seal.
    "beacon": ((39, "right"), (38, ""), (35, "right"), (16, "right jump"),
               (10, "right jump dash"), (2, "right"), (10, "right dash"), (80, "right")),
    "annex": ((38, "right"), (10, "right dash"), (5, "right"), (34, "right jump"),
              (10, "right dash"), (70, "right")),
    "observatory": ((45, "right"), (46, ""), (42, "right"), (35, "right jump"), (80, "right")),
    # Use the relay to reach the small island, then brake above the final beacon.
    "overpressure": ((56, "right"), (10, "right dash"), (1, "right"), (10, "right dash"),
                     (12, "right"), (15, "right jump"), (10, "right up dash"), (27, ""), (35, "right")),
}


FRAGMENT_ROUTES: dict[str, Route] = {
    **ROUTES,
    # Take a second leap from the loading platform for the suspended fragment.
    "dock": ROUTES["dock"][:2] + ((6, ""), (12, "jump"), (26, ""), (34, "right"),
                                  (34, "right jump"), (70, "right")),
    # Loop above the conduit instead of taking the short crossing from the floor.
    "service": ROUTES["service"][:3] + ((15, "jump"), (10, "left up dash"), (14, "left"),
                                        (18, "right"), (34, "right jump"), (70, "right")),
    # Use an upward dash to reach the machine roof, then descend to the beacon.
    "turbine": ROUTES["turbine"][:4] + ((17, "right"), (6, ""), (15, "jump"), (10, "up dash"),
                                         (28, "right"), (38, "left"), (85, "right")),
    "vault": ROUTES["vault"][:2] + ((70, "right"), (12, ""), (25, "right")),
}


SECRET_ROUTES: dict[str, Route] = {
    "service": ((48, "right"), (10, "right dash"), (1, "right interact")),
    "vault": ((52, "right"), (42, ""), (35, "right"), (1, "right interact")),
}


ECHO_ROUTES: dict[str, Route] = {
    # Ride the well high, dash left to the practice hydrophone, then return to the route.
    "observatory": ((53, "right"), (58, ""), (10, "left up dash"), (14, "left"),
                    (10, ""), (1, "interact"), (44, ""), (60, "right"),
                    (35, "right jump"), (90, "right")),
}


LOG_ROUTES: dict[str, Route] = {
    "dock": ROUTES["dock"][:4] + ((12, "right"), (1, "right interact")),
    "intake": ((22, "right"), (1, "right interact")),
    "plenum": ROUTES["plenum"][:-1] + ((32, "right"), (1, "right interact")),
    "service": ((38, "right"), (1, "right interact")),
    "vent": ((22, "right"), (1, "right interact")),
    "upwell": ROUTES["upwell"][:-1] + ((42, "right"), (1, "right interact")),
    "grid": ROUTES["grid"][:-1] + ((43, "right"), (1, "right interact")),
    "turbine": ROUTES["turbine"][:-1] + ((23, "right"), (1, "right interact")),
    "vault": ((38, "right"), (1, "right interact")),
    "breakwater": ROUTES["breakwater"][:-1] + ((9, "right"), (1, "right interact")),
    "spire": ROUTES["spire"][:-1] + ((8, "left"), (1, "left interact")),
    "beacon": ROUTES["beacon"][:-1] + ((5, "right"), (1, "right interact")),
    "annex": ROUTES["annex"][:2] + ((1, "right interact"),),
    "observatory": ROUTES["observatory"][:4] + ((25, "right"), (1, "right interact")),
    "overpressure": ROUTES["overpressure"][:4] + ((6, "right"), (1, "right interact")),
}
