from __future__ import annotations

from textual import work

from src import history, search_history
from src.strings import text as tr
from src.tui.widgets.action_bar import ActionBar
from src.tui.widgets.card_grid import CardGrid
from src.tui.widgets.settings_rows import BAD, GOOD, SettingRow
from src.tui.widgets.video_list import VideoListItem


class SettingsActionsMixin:
    """What the Settings page does beyond storing a value: clear data, re-read the file, restyle the app.

    The screen provides ``_answer`` (say something in a row) and ``_refresh_rows``.
    """

    def _clear(self, row: SettingRow) -> None:
        if row.fld.key == "clear_cache":
            self._clear_cache(row)
        elif row.fld.key == "clear_history":
            history.clear()
            self._answer(row, tr("settings_screen.history_cleared"), GOOD)
        elif row.fld.key == "clear_search_history":
            search_history.clear()
            self._answer(row, tr("settings_screen.search_history_cleared"), GOOD)

    @work(thread=True, exclusive=True, group="settings_clear")
    def _clear_cache(self, row: SettingRow) -> None:
        removed = self.app.cache.clear_all()
        self.app.call_from_thread(self._answer, row, tr("settings_screen.cache_cleared", count=removed), GOOD)

    def _reload(self, row: SettingRow) -> None:
        config = self.app.config
        error = config.reload()
        if error:
            self._answer(row, tr("settings_screen.reload_failed", error=error), BAD)
            return
        self._apply_theme()
        self._refresh_rows()
        self._answer(row, tr("settings_screen.reloaded", name=config.path.name), GOOD)

    def _apply_theme(self) -> None:
        self.app.remove_class("theme-crimson", "theme-amber", "theme-ocean", "theme-midnight")
        self.app.add_class(f"theme-{self.app.config.theme}")
        self._refresh_live_theme()

    def _refresh_live_theme(self) -> None:
        """Restyle the pages underneath, which Textual leaves out, and re-render markup that bakes the theme color."""
        for screen in self.app.screen_stack:
            screen.update_node_styles(animate=False)
            for item in screen.query(VideoListItem):
                item.refresh_markup()
            for grid in screen.query(CardGrid):
                grid.refresh_theme()
            for bar in screen.query(ActionBar):
                bar.refresh_theme()
