"""The looks: which list panel and detail panel a screen shows for the ``look`` and ``pageless`` settings.

A look is a pair of widgets in ``PANELS``. Its list panel subclasses ``VideoListPanel`` and keeps the held entries,
marks and filter in the fields of that class, so that ``adopt`` can hand them to the panel of another look.
"""

from __future__ import annotations

from src.config import Config
from src.tui.widgets.card_info import CardInfo
from src.tui.widgets.card_list import CardListPanel
from src.tui.widgets.detail_panel import DetailPanel
from src.tui.widgets.pageless_list import PagelessList
from src.tui.widgets.video_list import VideoListPanel

CLASSIC = "classic"
PAGELESS = "pageless"
MODERN = "modern"

PANELS: dict[str, tuple[type[VideoListPanel], type[DetailPanel]]] = {
    CLASSIC: (VideoListPanel, DetailPanel),
    PAGELESS: (PagelessList, DetailPanel),
    MODERN: (CardListPanel, CardInfo),
}


def current(config: Config, *, cards: bool = True) -> str:
    """The look to show: Modern, where the screen has ``cards``, or Classic with or without pages.

    One that is not built reads as Classic.
    """
    wanted = MODERN if cards and config.look == MODERN else PAGELESS if config.pageless else CLASSIC
    return wanted if wanted in PANELS else CLASSIC
