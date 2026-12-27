"""Paged video list: a page is as many entries as the list has room for, one page shown at a time."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from contextlib import nullcontext
from functools import partial

from textual.app import ComposeResult
from textual.message import Message
from textual.widget import Widget
from textual.widgets import ListItem, ListView, LoadingIndicator, Static

from src import fuzzy, logger
from src.entries import Entry
from src.strings import text
from src.tui.fmt import escape_markup
from src.tui.pagination import Page
from src.tui.widgets.list_cursor import ListCursorMixin
from src.tui.widgets.list_filter import FilterBar, ListFilterMixin
from src.tui.widgets.list_footer import ListFooterMixin
from src.tui.widgets.list_pages import ListPagesMixin, _same
from src.tui.widgets.page_indicator import PageIndicator
from src.tui.widgets.video_rows import HeaderListItem, VideoListItem

_MAX_MESSAGE = 400  # a raw exception text can be a whole page of HTML


class VideoListPanel(ListPagesMixin, ListCursorMixin, ListFilterMixin, ListFooterMixin, Widget):
    """Every loaded entry, deduplicated by id, shown a page at a time; a page fills the list and never scrolls.

    A change of height cuts the pages again and keeps the selected video (``_keep_place``). While a filter is active
    the list shows the ranked matches instead; paging, the indicator and the cursor all follow what is shown.
    """

    class Selected(Message):
        """Cursor moved to a new item."""
        def __init__(self, entry: Entry) -> None:
            super().__init__()
            self.entry = entry

    class Activated(Message):
        """User pressed Enter on an item."""
        def __init__(self, entry: Entry) -> None:
            super().__init__()
            self.entry = entry

    class PageChangeRequested(Message):
        """User wants to switch page. direction: +1 or -1."""
        def __init__(self, direction: int) -> None:
            super().__init__()
            self.direction = direction

    class PageShown(Message):
        """Other rows were put on screen (another page, folder, filter or tab); see ``shown_entries``."""

    class MoreWanted(Message):
        """The cursor of a list without pages came a screenful further, or with ``at_end`` onto the last entry."""
        def __init__(self, *, at_end: bool) -> None:
            super().__init__()
            self.at_end = at_end

    LIST_VIEW: type[ListView] = ListView
    INDICATOR: type[PageIndicator] = PageIndicator

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._init_pages()
        self._current_page: int = 0
        self._is_loading: bool = False
        self._rows: list[VideoListItem] = []
        self._headers: tuple[str | None, ...] = ()
        self._wanted: Entry | None = None
        self._items_by_id: dict[str, VideoListItem] = {}
        self._marked: set[str] = set()
        self._playing_id: str | None = None
        self._filter: str = ""
        self._matcher: Callable[[list[Entry], str], list[Entry]] = fuzzy.rank
        self._group_by: Callable[[Entry], str] | None = None
        self._show_count: bool = False
        self._progress: str = ""
        self._notice: str = ""
        self._hidden = 0
        self._played_shown = False
        self._lv: ListView
        self._filter_bar: FilterBar
        self._anim: LoadingIndicator
        self._breadcrumb: Static
        self._message: Static
        self._page_indicator: PageIndicator

    def compose(self) -> ComposeResult:
        yield Static("", id="list-breadcrumb", markup=True)
        yield LoadingIndicator(id="list-loading-anim")
        yield Static("", id="list-message", markup=True)
        yield self.LIST_VIEW(id="list-view")
        yield FilterBar(placeholder=text("video_list.filter_placeholder"), id="list-filter")
        yield self.INDICATOR(id="list-page-indicator")

    def on_mount(self) -> None:
        self._lv = self.query_one("#list-view")
        self._anim = self.query_one("#list-loading-anim", LoadingIndicator)
        self._breadcrumb = self.query_one("#list-breadcrumb", Static)
        self._message = self.query_one("#list-message", Static)
        self._filter_bar = self.query_one("#list-filter", FilterBar)
        self._page_indicator = self.query_one("#list-page-indicator", PageIndicator)
        self._lv.focus()

    def on_resize(self) -> None:
        self._reflow()

    @property
    def is_loading(self) -> bool:
        return self._is_loading

    def load_page(
        self, page_num: int, *, cursor: str = "first", focus_id: str | None = None, focus: bool = True
    ) -> bool:
        """Show a page with the cursor on `focus_id`, else its first or last row. False if the page is not held.

        `focus=False` keeps keyboard focus where it is (the filter bar while typing).
        """
        page = self._view_pages().get(page_num)
        if page is None:
            return False
        entries = self._view_entries()[page.start:page.stop]
        fallback = entries[-1] if cursor == "last" else entries[0]
        wanted = next((e for e in entries if focus_id is not None and e.get("id") == focus_id), fallback)
        self._draw(page_num, wanted)
        if focus:
            self._lv.focus()
        logger.stage("first rows")
        return True

    def _draw(self, page_num: int, wanted: Entry, *, quiet: bool = False) -> None:
        """Put a page on screen with the cursor on ``wanted``. ``quiet``: it was selected already, so say nothing."""
        page = self._view_pages()[page_num]
        self._show_rows()
        self._put_rows(page, wanted, quiet)
        self._page_on_screen(page_num, page)

    def _show_rows(self) -> None:
        """The rows take the place of the spinner or the message."""
        self._is_loading = False
        self._message.display = False
        self._lv.display = True
        self._anim.display = False

    def _put_rows(self, page: Page, wanted: Entry, quiet: bool) -> None:
        with self._lv.prevent(ListView.Highlighted) if quiet else nullcontext():
            swap = self._render_rows(page)
        self._wanted = wanted
        item = self._rows[next(i for i, row in enumerate(self._rows) if row.entry is wanted)]
        self.call_next(partial(self._place_cursor, item, swap, quiet))

    async def _place_cursor(self, item: VideoListItem, swap: list[Awaitable[None]], quiet: bool) -> None:
        """Highlight ``item`` once the rows of the page before are gone: until then they shift its position.

        Nothing is painted meanwhile, so the list never shows a blank or half-changed page.
        """
        with self.app.batch_update():
            for step in swap:
                await step
            if item not in self._rows or item not in self._lv.children:
                return
            self._wanted = None
            with self._lv.prevent(ListView.Highlighted) if quiet else nullcontext():
                self._lv.index = self._lv.children.index(item)

    def _page_on_screen(self, page_num: int, page: Page) -> None:
        self._current_page = page_num
        if not self._filter:
            self._visited = max(self._visited, page.stop)
        self._update_page_indicator()
        self.post_message(self.PageShown())

    def _render_rows(self, page: Page | None) -> list[Awaitable[None]]:
        """Replace the rows by those of ``page``, None for an empty list. Returns what is still under way."""
        self._rows = []
        self._headers = page.headers if page else ()
        self._items_by_id.clear()
        removed = self._lv.clear()
        return [removed, *self._mount_rows(page, 0)] if page else [removed]

    def _mount_rows(self, page: Page, first: int) -> list[Awaitable[None]]:
        """Append the rows of ``page`` from its ``first`` entry on, each header above its entry."""
        items: list[ListItem] = []
        entries = self._view_entries()[page.start:page.stop]
        for entry, height, label in list(zip(entries, page.heights, page.headers, strict=True))[first:]:
            if label is not None:
                items.append(HeaderListItem(label))
            vid = entry.get("id", "")
            item = VideoListItem(
                entry, height=height, marked=vid in self._marked, playing=bool(vid) and vid == self._playing_id
            )
            if vid:
                self._items_by_id[vid] = item
            self._rows.append(item)
            items.append(item)
        if not self._lv.is_attached:  # quitting has begun: mounting would raise
            return []
        return [self._lv.extend(items)]

    def _reflow(self) -> None:
        """The room for the list may have changed: cut the pages again for it, with the selected video in view."""
        if self._height == self._list_height():
            return
        self._paginate()
        self._keep_place()

    def _keep_place(self) -> None:
        """The pages were cut again: show the one that now holds the selected video, touching few rows."""
        if self._is_loading and self._current_page:
            self._current_page = self.total_pages + 1
        if not self._lv.display or not self._rows or not self._view_pages():
            self._update_page_indicator()
            return
        selected = self._wanted or self.selected_entry or self._rows[0].entry
        page_num = self._page_holding(selected)
        if page_num is None:
            self.load_page(min(self._current_page, self.total_pages), focus=False)
        elif self._fit_rows(self._view_pages()[page_num]):
            self._page_on_screen(page_num, self._view_pages()[page_num])
        else:
            entries = self._view_entries()
            self._draw(page_num, next(e for e in entries if _same(e, selected)), quiet=True)

    def _fit_rows(self, page: Page) -> bool:
        """Turn the rows on screen into ``page`` by resizing them and adding or removing some at the end.

        False, with nothing changed, when the two pages do not start alike.
        """
        entries = self._view_entries()[page.start:page.stop]
        kept = min(len(self._rows), len(entries))
        if page.headers[:kept] != self._headers[:kept]:
            return False
        if not all(_same(row.entry, entry) for row, entry in zip(self._rows, entries, strict=False)):
            return False
        for row, height in zip(self._rows, page.heights, strict=False):
            row.styles.height = height
        for row in self._rows[kept:]:
            self._items_by_id.pop(row.entry.get("id", ""), None)
        nodes = list(self._lv.children)
        self._lv.remove_children(nodes[nodes.index(self._rows[kept - 1]) + 1:])
        del self._rows[kept:]
        self._headers = page.headers
        self._mount_rows(page, kept)
        return True

    def can_go_next(self) -> bool:
        if self._is_loading:
            return False
        return (self._current_page + 1) in self._view_pages()

    def can_go_prev(self) -> bool:
        if self._is_loading:
            return False
        return self._current_page > 1 and (self._current_page - 1) in self._view_pages()

    def turn_page(self, step: int) -> bool:
        """The next (1) or previous (-1) page. False when it is not held."""
        if not (self.can_go_next() if step > 0 else self.can_go_prev()):
            return False
        return self.load_page(self._current_page + step)

    def clear_and_set_loading(self) -> None:
        """Wipe all pages and show the loading indicator."""
        self._marked.clear()
        self._group_by = None
        self._show_count = False
        self._progress = ""
        self._notice = ""
        self._hidden = 0
        self._played_shown = False
        self._reset_filter()
        self._clear_pages()
        self._is_loading = True

        self._anim.display = True
        self._message.display = False
        self._lv.display = False
        self._render_rows(None)

        self._breadcrumb.update("")
        self._update_page_indicator()

    def finish_loading(self) -> None:
        self._is_loading = False
        if self._anim.display:
            self._anim.display = False
            self._lv.display = True
            self._lv.focus()
        self._update_page_indicator()

    def show_next_page_loading(self) -> None:
        """Show the spinner under the number of the page to come, until ``append_pages`` or ``load_page``."""
        self._current_page += 1
        self._is_loading = True
        self._render_rows(None)
        self._anim.display = True
        self._message.display = False
        self._lv.display = False
        self._update_page_indicator()

    def stop_waiting(self) -> None:
        """Nothing came after ``show_next_page_loading``: back to the last entry."""
        self.load_page(self.total_pages, cursor="last")

    def set_breadcrumb(self, text: str) -> None:
        self._breadcrumb.update(f"[dim]{escape_markup(text)}[/dim]")

    def _show_message(self, markup: str) -> None:
        """Replace the list with a wrapping message (empty list, failed load): the one-line breadcrumb would cut it."""
        self._is_loading = False
        self._anim.display = False
        self._lv.display = False
        self._message.update(markup)
        self._message.display = True

    def set_empty_message(self, msg: str) -> None:
        self._show_message(f"[dim]{escape_markup(msg)}[/dim]")

    def set_error_message(self, msg: str) -> None:
        self._show_message(f"[#ff4444]{escape_markup(msg[:_MAX_MESSAGE])}[/#ff4444]")

    def update_entry_by_id(self, vid_id: str, entry: Entry) -> None:
        """Replace an entry (held page and visible row) with its enriched version."""
        self._replace_held(vid_id, entry)
        if self._filter:
            self._rebuild_filtered()
            self._paginate()

        item = self._items_by_id.get(vid_id)
        if item is None:
            return
        item.entry = entry
        item.refresh_markup()

    def append_pages(self, entries: list[Entry], show: bool) -> None:
        """Add a fetched extension after the full set; with ``show`` land on its first new entry."""
        held = self.loaded_count + self._dropped
        self.add_entries(entries)
        if not show:
            return
        fresh = self._entries[held - self._dropped:]
        page = self._page_holding(fresh[0]) if fresh else None
        if page is None or not self.load_page(page, focus_id=fresh[0].get("id")):
            self.finish_loading()

    def set_playing(self, vid: str | None) -> None:
        """Badge this id as now playing from the next render on."""
        self._playing_id = vid

    def set_view_options(self, *, group_by: Callable[[Entry], str] | None = None, show_count: bool = False) -> None:
        """Day headers (`group_by` returns a row's label) and the footer item count. Reset on every view change."""
        self._group_by = group_by
        self._show_count = show_count
        self._paginate()
        self._update_page_indicator()

    def replace_entries(self, entries: list[Entry], *, focus_id: str | None = None) -> None:
        """Swap the full entry set (after a removal or undo), keeping the filter, marks and, if possible, the page."""
        self._set_entries(entries)
        self._marked &= self._seen_ids
        if not self._view_pages():
            self._current_page = 1
            self._render_rows(None)
            self._update_page_indicator()
            return
        page = self.page_of(focus_id) or min(max(self._current_page, 1), self.total_pages)
        self.load_page(page, focus_id=focus_id, focus=self.list_has_focus())
