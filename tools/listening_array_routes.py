"""Held-input replays for the terminal listening array's main rooms."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tools.campaign_routes import Route


_VAULT_PERCH: Route = ((52, "right"), (42, ""), (35, "right"))
_VAULT_EXIT: Route = ((75, "right"), (16, "right jump"), (19, ""),
                      (24, "right jump"), (54, "right"))
_BREAKWATER_LIP: Route = ((56, "right"), (10, "right dash"), (11, "right"),
                          (15, "right jump"), (10, "right jump dash"))
_SPIRE_RIGHT_SHELF: Route = ((14, "left"), (36, "left jump"), (9, "left"), (34, "left jump"),
                             (40, "left up grab"), (24, "right"), (16, "right jump"),
                             (24, ""), (11, "left"), (25, "left jump"))
_BEACON_RETURN: Route = ((39, "right"), (38, ""), (35, "right"), (16, "right jump"),
                         (10, "right jump dash"), (2, "right"), (10, "right dash"),
                         (8, "right"), (7, "left"), (26, "left jump"))

ARRAY_ROUTES: dict[str, Route] = {
    # Drop under the bulkhead and take the two lit steps back up.
    "vault": _VAULT_PERCH + _VAULT_EXIT,
    # Take the jet through the fractured wall, then jump from the wider lip.
    "breakwater": _BREAKWATER_LIP + ((80, "right"),),
    # Climb from the right inlet, cross to the right shelf, and turn back above it.
    "spire": _SPIRE_RIGHT_SHELF + ((65, "left"),),
    # Pass the lower seal, brake in the end bay, and jump onto the upper return.
    "beacon": _BEACON_RETURN + ((65, "left"),),
}

ARRAY_FRAGMENT_ROUTES: dict[str, Route] = dict(ARRAY_ROUTES)

ARRAY_LOG_ROUTES: dict[str, Route] = {
    "vault": ((38, "right"), (1, "right interact")),
    "breakwater": _BREAKWATER_LIP + ((9, "right"), (1, "right interact")),
    "spire": _SPIRE_RIGHT_SHELF + ((41, "left"), (1, "left interact")),
    "beacon": _BEACON_RETURN + ((12, "left"), (1, "left interact")),
}

ARRAY_SECRET_ROUTES: dict[str, Route] = {
    "vault": _VAULT_PERCH + ((1, "right interact"),),
}

ARRAY_CONTINUATIONS: dict[str, Route] = {
    # Interacting with the spare hatch already takes one step toward the descent.
    "vault": ((74, "right"),) + _VAULT_EXIT[1:],
}
