"""Build per-tick held and newly pressed action sets for scripted play."""

from collections.abc import Iterable, Iterator


Route = tuple[tuple[int, str], ...]


def held_frames(blocks: Iterable[tuple[int, str]]) -> Iterator[frozenset[str]]:
    """Yield the held actions for each tick described by ``(ticks, keys)`` blocks."""
    for ticks, keys in blocks:
        held = frozenset(keys.split())
        for _ in range(ticks):
            yield held


def input_frames(actions: Iterable[frozenset[str]]) -> Iterator[tuple[frozenset[str], frozenset[str]]]:
    """Pair the held actions with the new presses on each logic tick."""
    previous: frozenset[str] = frozenset()
    for held in actions:
        yield held, held - previous
        previous = held
