"""Pixel-art canvas and top-level scene dispatch for TideLight."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from .viewmodel import CampaignViewModel
from .world import TICK_HZ

if TYPE_CHECKING:
    from .campaign import CampaignGame
    from .campaign_view import CampaignView

WIDTH = 320
HEIGHT = 180


def _time(ticks: int) -> str:
    seconds, remainder = divmod(ticks, TICK_HZ)
    minutes, seconds = divmod(seconds, 60)
    return f"{minutes:02}:{seconds:02}.{remainder * 100 // TICK_HZ:02}"


class View:
    """Own the shared 320×180 surfaces and delegate scenes to the campaign view."""

    def __init__(self) -> None:
        if not pygame.font.get_init():
            pygame.font.init()
        self.canvas = pygame.Surface((WIDTH, HEIGHT))
        self.scene = pygame.Surface((WIDTH, HEIGHT))
        self._campaign_view: CampaignView | None = None

    def draw(self, game: CampaignGame) -> pygame.Surface:
        if self._campaign_view is None:
            from .campaign_view import CampaignView

            self._campaign_view = CampaignView(self)
        return self._campaign_view.draw(CampaignViewModel(game))
