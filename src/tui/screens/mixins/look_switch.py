"""Changes a screen's list and detail panels in place when the look was changed in Settings."""

from __future__ import annotations

from textual.events import ScreenResume

from src import logger
from src.tui import looks
from src.tui.widgets.detail_panel import DetailPanel
from src.tui.widgets.video_list import VideoListPanel


class LookSwitchMixin:
    """The look of one screen: ``-look-<name>`` is its CSS class, and coming back to it applies a change.

    Needs ``_list``, ``_detail``, ``_sync_player_bar``, ``_reload_list`` and
    ``_cancel_pending_focus_and_thumb``.
    ``_LIST_WORKERS`` names the worker groups that fill the list: while one runs it holds the old panel, so the new one
    is loaded afresh instead of adopting the rows.
    """

    _LIST_WORKERS: frozenset[str]
    _look = looks.CLASSIC
    _CARDS = True
    """False: the screen's list is no grid of cards, so it is Classic while the others are Modern."""

    def _new_list(self, *, id: str) -> VideoListPanel:
        return looks.PANELS[self._look][0](id=id)

    def _new_detail(self, *, id: str) -> DetailPanel:
        return looks.PANELS[self._look][1](id=id)

    def _init_look(self) -> None:
        """Called first in ``compose``: the look the panels are made for."""
        self._set_look(looks.current(self.app.config, cards=self._CARDS))

    def _set_look(self, look: str) -> None:
        self.remove_class(f"-look-{self._look}")
        self._look = look
        self.add_class(f"-look-{look}")

    async def on_screen_resume(self, _: ScreenResume) -> None:
        look = looks.current(self.app.config, cards=self._CARDS)
        if look != self._look:
            logger.info("look → %s", look)
            await self._switch_look(look)
        else:
            self._list()._reflow()  # the card size may have changed

    async def _switch_look(self, look: str) -> None:
        """Put the panels of ``look`` where the old ones are, with the same rows and the same video selected."""
        old, old_detail = self._list(), self._detail()
        held = None if self._list_is_filling() else old.held_state()
        self._cancel_pending_focus_and_thumb()
        channel_mode = not old_detail.action_bar.display
        self._set_look(look)
        with self.app.batch_update():
            await self._replace(old, self._new_list(id=old.id))
            await self._replace(old_detail, self._new_detail(id=old_detail.id))
            if channel_mode:
                self._detail().set_channel_mode()
            if held:
                self._list().adopt(held)
            else:
                self._reload_list()
        self._sync_player_bar()
        self._list().focus_list()

    def _list_is_filling(self) -> bool:
        running = (w for w in self.workers if w.node is self and not w.is_finished)
        return self._list().is_loading or any(w.group in self._LIST_WORKERS for w in running)

    async def _replace(self, old: VideoListPanel | DetailPanel, new: VideoListPanel | DetailPanel) -> None:
        parent = old.parent
        place = parent.children.index(old)
        await old.remove()
        await parent.mount(new, **({"before": place} if place < len(parent.children) else {}))
