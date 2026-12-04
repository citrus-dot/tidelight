"""Held-action proofs for the four optional advanced drill rooms."""

from tools.campaign_routes import Route


ADVANCED_ROUTES: dict[str, Route] = {
    # Practice on the continuous deck, then use the same low launch at the cut.
    "hyper-lock": ((12, "right"), (1, "right down dash"), (28, "right jump"),
                   (23, "right"), (1, "right down dash"), (35, "right jump"), (60, "right")),
    # Land the angled dash on both drop trays. Use the second wave's returned charge at the seal.
    "wave-tank": ((28, "right"), (5, "right down dash"), (28, "right jump"),
                  (14, "right"), (5, "right down dash"), (15, "right jump"),
                  (10, "right jump dash"), (60, "right")),
    # Rebound from the left wall onto the practice deck, then rebound off the right wall to the exit.
    "bounce-shaft": ((19, "left"), (7, "up dash"), (33, "right jump"), (30, "right"),
                     (32, "right jump"), (4, "up dash"), (50, "left jump")),
    # Cross high rightward, return beneath the inlet, then ride the left wall to the high outlet.
    "surge-lock": ((12, "right"), (1, "right down dash"), (29, "right jump"), (14, "right"),
                   (50, "left"), (5, "left down dash"), (15, "left jump"),
                   (10, "left jump dash"), (34, "left"), (10, "up dash"),
                   (35, "right jump"), (25, "right")),
}
