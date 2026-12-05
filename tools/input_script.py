"""Expand authored input blocks into per-tick held action sets."""

from collections.abc import Iterable, Iterator


Route = tuple[tuple[int, str], ...]


def held_frames(blocks: Iterable[tuple[int, str]]) -> Iterator[frozenset[str]]:
    """Yield the held actions for each tick described by ``(ticks, keys)`` blocks."""
    for ticks, keys in blocks:
        held = frozenset(keys.split())
        for _ in range(ticks):
            yield held
