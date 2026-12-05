"""The authored graph and the camera share the campaign's actual room poses."""

from itertools import pairwise

import pygame
import pytest

from tidelight.campaign import ADVANCED_ROOMS, EXPEDITION_ROOMS, MAIN_ROOMS, CampaignGame
from tidelight.passage_layout import PASSAGE_LINKS, passage_link, passage_path
from tidelight.story import ROOMS
from tidelight.view import View
from test_campaign import start, touch


def test_links_cover_story_training_and_both_directions_of_each_hidden_room() -> None:
    pairs = set()
    for route in (MAIN_ROOMS, (*ADVANCED_ROOMS, *EXPEDITION_ROOMS)):
        pairs.update((left.id, right.id) for left, right in pairwise(route))
    for room in ROOMS:
        if room.branch:
            pairs.update(((room.id, room.branch), (room.branch, room.id)))
    assert {(link.source, link.target) for link in PASSAGE_LINKS} == pairs
    assert len(PASSAGE_LINKS) == len(pairs) == 29
    assert {(link.source, link.target) for link in PASSAGE_LINKS if link.kind == "chapter"} == {
        ("service", "vent"), ("turbine", "vault"),
    }


@pytest.mark.parametrize("rooms", (("dock", "intake"), ("plenum", "service"), ("service", "annex")))
def test_geometry_tracks_the_exit_and_arrival_pose(rooms) -> None:
    link = passage_link(*rooms)
    assert link is not None
    source, target = (291.25, 94.5), (29.75, 146.25)
    path = passage_path(link, source, target)
    assert path.sample(0) == source
    assert path.sample(1) == pytest.approx(tuple(a + b for a, b in zip(path.target_origin, target, strict=True)))
    axis = 0 if link.axis == "x" else 1
    assert (path.target_port[axis] - path.source_port[axis]) * link.sign == link.length


def test_camera_moves_only_in_full_motion_mode() -> None:
    game = CampaignGame()
    view = View()
    start(game)
    touch(game, "B")

    def frame() -> bytes:
        return pygame.image.tobytes(view.draw(game), "RGB")

    before = frame()
    for _ in range(7):
        game.step()
    assert frame() != before

    game.step(pressed={"motion"})
    static_departure = frame()
    game.step()
    assert frame() == static_departure

    passage = game.passage
    assert passage is not None
    while passage.progress < 0.60:
        game.step()
    static_arrival = frame()
    assert static_arrival != static_departure
    game.step()
    assert frame() == static_arrival
