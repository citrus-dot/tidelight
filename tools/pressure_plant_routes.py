"""Held-action routes for the remodeled pressure plant in chapter two."""

Route = tuple[tuple[int, str], ...]

_UPWELL_ASCENT: Route = ((14, "right"), (35, "right jump"), (4, "right"), (44, ""))
_GRID_CROSSING: Route = ((30, "right"), (15, "right jump"), (10, "right jump dash"),
                         (1, "right"), (10, "right dash"))
_TURBINE_TRANSFER: Route = ((59, "right"), (10, "right dash"), (18, ""), (10, "right dash"))


PLANT_ROUTES: dict[str, Route] = {
    # Drop into the broad manifold and transfer from its jet onto the rim.
    "vent": ((61, "right"), (10, "right dash"), (80, "right")),
    # Brake in the upflow, cross the midpoint shelf, then jump to the upper riser.
    "upwell": _UPWELL_ASCENT + ((46, "right"), (30, "right jump"), (70, "right")),
    # Replace the dash halfway across the wide gap.
    "grid": _GRID_CROSSING + ((65, "right"),),
    # Jet into the air relay, let the current lift the drone, and breach the upper seal.
    "turbine": _TURBINE_TRANSFER + ((100, "right"),),
}


PLANT_FRAGMENT_ROUTES: dict[str, Route] = {
    **PLANT_ROUTES,
    "turbine": _TURBINE_TRANSFER + ((17, "right"), (6, ""), (15, "jump"),
                                     (28, "right"), (38, "left"), (85, "right")),
}


PLANT_LOG_ROUTES: dict[str, Route] = {
    "vent": ((22, "right"), (1, "right interact")),
    "upwell": _UPWELL_ASCENT + ((42, "right"), (1, "right interact")),
    "grid": _GRID_CROSSING + ((43, "right"), (1, "right interact")),
    "turbine": _TURBINE_TRANSFER + ((21, "right"), (1, "right interact")),
}
