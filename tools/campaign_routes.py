"""Deterministic held-action routes for TideLight's original campaign rooms.

Each block holds its actions for a fixed number of 60 Hz simulation steps.
Action presses are the difference from the preceding block's held actions.
Routes begin on a fresh room with all keys released.
"""

from tools.listening_array_routes import ARRAY_FRAGMENT_ROUTES, ARRAY_LOG_ROUTES, ARRAY_ROUTES, ARRAY_SECRET_ROUTES
from tools.pressure_plant_routes import PLANT_FRAGMENT_ROUTES, PLANT_LOG_ROUTES, PLANT_ROUTES


Route = tuple[tuple[int, str], ...]
SERVICE_TRENCH: Route = ((12, "right jump"), (25, "jump"), (1, ""),
                         (15, "right jump"), (10, "right jump dash"), (30, "right"))


ROUTES: dict[str, Route] = {
    # Leap onto the first loading platform, then across to the dock stairs.
    "dock": ((30, "right"), (32, "right jump"), (30, "right"), (34, "right jump"), (50, "right")),
    # Jump from the lip, then carry the dash across the open intake.
    "intake": ((27, "right"), (15, "right jump"), (10, "right jump dash"),
               (23, "right"), (28, "right jump"), (80, "right")),
    # Kick away from the wall, then turn the rising dash back into the opening.
    "plenum": ((14, "right"), (36, "right jump"), (4, "right"), (34, "right jump"),
               (2, "right"), (15, "right jump"), (10, "right up dash"), (85, "right")),
    # Cross via the lit lower island and jump into the high service seal.
    "service": ((48, "right"), (10, "right dash"), (24, "right")) + SERVICE_TRENCH,
    **PLANT_ROUTES,
    **ARRAY_ROUTES,
    "annex": ((38, "right"), (10, "right dash"), (7, "right"), (30, "right jump"),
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
    # The fragment shelf opens a higher trajectory across the trench.
    "service": ROUTES["service"][:3] + ((15, "jump"), (10, "left up dash"), (14, "left"),
                                        (18, "right"), (32, "right jump"), (10, "right jump dash"),
                                        (7, "right"), (24, "")),
    **PLANT_FRAGMENT_ROUTES,
    **ARRAY_FRAGMENT_ROUTES,
}


SECRET_ROUTES: dict[str, Route] = {
    "service": ((48, "right"), (10, "right dash"), (1, "right interact")),
    **ARRAY_SECRET_ROUTES,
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
    **PLANT_LOG_ROUTES,
    **ARRAY_LOG_ROUTES,
    "annex": ROUTES["annex"][:2] + ((1, "right interact"),),
    "observatory": ROUTES["observatory"][:4] + ((25, "right"), (1, "right interact")),
    "overpressure": ROUTES["overpressure"][:4] + ((6, "right"), (1, "right interact")),
}
