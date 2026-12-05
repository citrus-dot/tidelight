"""Presentation-layer boundaries for the campaign view model."""

import pytest

from tidelight.campaign import CampaignGame
from tidelight.viewmodel import CampaignViewModel


def test_view_model_exposes_presentation_fields_but_not_model_internals() -> None:
    game = CampaignGame()
    vm = CampaignViewModel(game)

    assert vm.mode == game.mode
    assert vm.room.id == game.room.id
    assert vm.world.identity == id(game.world)
    assert vm.progress.cleared == frozenset(game.progress.cleared)

    with pytest.raises(AttributeError):
        _ = vm.world._relay_ready_at
    with pytest.raises(AttributeError):
        _ = vm._message


def test_view_model_collections_are_read_only_snapshots() -> None:
    vm = CampaignViewModel(CampaignGame())

    with pytest.raises(AttributeError):
        vm.progress.cleared.add("dock")
    with pytest.raises(TypeError):
        vm.progress.best["dock"] = 100
