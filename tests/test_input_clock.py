"""Fixed-step input translation and canvas scaling."""

import pygame

from tidelight.app import FixedStepClock, Keyboard, viewport


def key(kind: int, code: int) -> pygame.event.Event:
    return pygame.event.Event(kind, key=code)


def test_press_survives_zero_step_and_only_reaches_the_first_catchup_step() -> None:
    clock = FixedStepClock()
    keyboard = Keyboard()
    keyboard.handle(key(pygame.KEYDOWN, pygame.K_z))
    assert clock.advance(8) == 0
    assert clock.advance(26) == 2
    assert keyboard.snapshot() == ({"jump"}, {"jump"})
    assert keyboard.snapshot() == ({"jump"}, set())


def test_keyboard_aliases_repeat_fast_taps_and_focus() -> None:
    keyboard = Keyboard()
    keyboard.handle(key(pygame.KEYDOWN, pygame.K_z))
    assert keyboard.snapshot() == ({"jump"}, {"jump"})
    keyboard.handle(key(pygame.KEYDOWN, pygame.K_z))
    keyboard.handle(key(pygame.KEYDOWN, pygame.K_SPACE))
    keyboard.handle(key(pygame.KEYUP, pygame.K_z))
    assert keyboard.snapshot() == ({"jump"}, set())
    keyboard.handle(pygame.event.Event(pygame.WINDOWFOCUSLOST))
    assert keyboard.snapshot() == (set(), set())
    keyboard.handle(key(pygame.KEYDOWN, pygame.K_x))
    keyboard.handle(key(pygame.KEYUP, pygame.K_x))
    assert keyboard.snapshot() == (set(), {"dash"})


def test_clock_limits_long_stalls() -> None:
    clock = FixedStepClock()
    assert clock.advance(15) == 0
    assert clock.advance(500) == 6
    assert clock.advance(2) == 1


def test_canvas_integer_scale_and_centering() -> None:
    assert viewport((1280, 720)) == pygame.Rect(0, 0, 1280, 720)
    assert viewport((1000, 700)) == pygame.Rect(20, 80, 960, 540)
