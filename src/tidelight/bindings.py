"""Default controls and validation for saved physical key overrides."""

from collections.abc import Mapping

import pygame


ACTION_LABELS = {
    "left": "Move left",
    "right": "Move right",
    "up": "Move up",
    "down": "Move down",
    "jump": "Jump",
    "dash": "Dash",
    "grab": "Grip",
    "interact": "Interact",
    "restart": "Restart room",
}

DEFAULT_KEYS = {
    "left": (pygame.K_LEFT, pygame.K_a),
    "right": (pygame.K_RIGHT, pygame.K_d),
    "up": (pygame.K_UP, pygame.K_w),
    "down": (pygame.K_DOWN, pygame.K_s),
    "jump": (pygame.K_z, pygame.K_SPACE),
    "dash": (pygame.K_x,),
    "grab": (pygame.K_c, pygame.K_LSHIFT, pygame.K_RSHIFT),
    "interact": (pygame.K_e,),
    "restart": (pygame.K_r,),
}

FIXED_KEYS = {
    pygame.K_RETURN: "start",
    pygame.K_KP_ENTER: "start",
    pygame.K_ESCAPE: "back",
    pygame.K_TAB: "select",
    pygame.K_j: "journal",
    pygame.K_o: "settings",
    pygame.K_F1: "debug",
    pygame.K_F2: "assist",
    pygame.K_F3: "motion",
    pygame.K_F4: "mute",
}

CANCEL_KEY = pygame.K_ESCAPE


def keys_for(action: str, overrides: Mapping[str, int]) -> tuple[int, ...]:
    if action in overrides:
        return (overrides[action],)
    return DEFAULT_KEYS[action]


def keymap(overrides: Mapping[str, int]) -> dict[int, str]:
    return FIXED_KEYS | {key: action for action in DEFAULT_KEYS for key in keys_for(action, overrides)}


def key_name(key: int) -> str:
    names = {
        pygame.K_RETURN: "Enter",
        pygame.K_KP_ENTER: "Num Enter",
        pygame.K_ESCAPE: "Esc",
        pygame.K_LSHIFT: "LShift",
        pygame.K_RSHIFT: "RShift",
    }
    return names.get(key) or pygame.key.name(key).title()


def _supported(key: object) -> bool:
    return type(key) is int and 0 < key < 2**31 and bool(pygame.key.name(key))


def binding_error(overrides: Mapping[str, int], action: str, key: int) -> str:
    if not _supported(key):
        return "This key cannot be assigned."
    if key in FIXED_KEYS:
        return f"{key_name(key)} is reserved."
    existing = keymap(overrides).get(key)
    if existing and existing != action:
        return f"{key_name(key)} is used by {ACTION_LABELS[existing]}."
    return ""


def decode_bindings(value: object) -> dict[str, int]:
    """Read the optional save field, falling back to complete default controls."""
    if not isinstance(value, dict) or any(
        action not in DEFAULT_KEYS or not _supported(key) for action, key in value.items()
    ):
        return {}

    mapped_keys = [key for action in DEFAULT_KEYS for key in keys_for(action, value)]
    if len(mapped_keys) != len(set(mapped_keys)) or set(FIXED_KEYS).intersection(mapped_keys):
        return {}
    return dict(value)
