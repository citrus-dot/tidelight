"""Continue from the same world position after a hidden-channel round trip."""

from tools.campaign_routes import SERVICE_TRENCH, Route
from tools.listening_array_routes import ARRAY_CONTINUATIONS


BRANCH_CONTINUATIONS: dict[str, Route] = {
    # The entry interaction took the first walking step beyond the opened seal.
    "service": ((23, "right"),) + SERVICE_TRENCH,
    **ARRAY_CONTINUATIONS,
}
