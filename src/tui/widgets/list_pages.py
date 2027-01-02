"""What ``VideoListPanel`` holds: one flat entry list, cut into pages for the height the list has now."""

from __future__ import annotations

from typing import Any

from textual.widgets import Input

from src import logger
from src.entries import Entry
from src.tui.pagination import Page, entry_heights, paginate
from src.tuning import MAX_ENTRIES_IN_MEMORY as _MAX_ENTRIES_IN_MEMORY
from src.tuning import PAGES_KEPT_BEHIND

_BAR_ROWS = 2
"""The breadcrumb and the page indicator; an open filter bar takes one more."""
_SCREEN_ROWS = 4
"""Header, tabs and footer of the main screen: a guess at the panel's height before its first layout."""


_HELD = (
    "_entries", "_seen_ids", "_dropped", "_visited", "_anchor", "_marked", "_playing_id", "_filter", "_matcher",
    "_group_by", "_show_count", "_progress", "_notice", "_hidden", "_played_shown",
)
"""The fields that say what the panel holds, as opposed to how it shows it: what one look hands to the next."""


def _same(a: Entry, b: Entry) -> bool:
    """The same row, also after one of them was replaced by an enriched copy."""
    return a is b or bool(a.get("id")) and a.get("id") == b.get("id")


class ListPagesMixin:
    """The entries of ``VideoListPanel`` and the pages cut from them.

    ``_entries`` is every loaded entry; ``_filtered`` the ranked matches while ``_filter`` is set. ``_pages`` and
    ``_filtered_pages`` hold only positions, so cutting again for another height loses nothing. Needs ``_filter``,
    the fields in ``_HELD``, ``_filter_bar``, ``_breadcrumb``, ``_message``, ``_current_page``, ``selected_entry``,
    ``_show_message``, ``load_page``, ``_keep_place``, ``size`` and ``app``.
    """

    def _init_pages(self) -> None:
        self._entries: list[Entry] = []
        self._filtered: list[Entry] = []
        self._pages: dict[int, Page] = {}
        self._filtered_pages: dict[int, Page] = {}
        self._seen_ids: set[str] = set()
        self._dropped = 0
        self._visited = 0
        self._height = 0
        self._anchor: Entry | None = None

    def _clear_pages(self) -> None:
        self._init_pages()
        self._current_page = 0

    def _list_height(self) -> int:
        """Rows for entries, worked out rather than read off the list: right before the layout caught up."""
        rows = self.size.height or self.app.size.height - _SCREEN_ROWS
        return max(1, rows - _BAR_ROWS - bool(self._filter_bar.display))

    @property
    def page_size(self) -> int:
        """Entries on a full page without day headers, at the current height."""
        return len(entry_heights(self._list_height()))

    @property
    def current_page(self) -> int:
        return self._current_page

    @property
    def first_page(self) -> int:
        """1, or a later number once the start of a long feed was dropped."""
        return min(self._view_pages(), default=1)

    @property
    def total_pages(self) -> int:
        """Pages of what is shown (the filtered set while filtering)."""
        return max(self._view_pages(), default=1)

    @property
    def entries_left(self) -> int:
        """Entries from the page on screen to the end of what is shown: what the user still has to look at."""
        page = self._view_pages().get(self._current_page)
        return len(self._view_entries()) - page.start if page else 0

    @property
    def loaded_count(self) -> int:
        """Entries held in the full set (not the filtered one)."""
        return len(self._entries)

    @property
    def seen_ids(self) -> set[str]:
        return set(self._seen_ids)

    def visited_entries(self) -> list[Entry]:
        """Every held entry, in order."""
        return list(self._entries)

    def all_unseen_entries(self) -> list[Entry]:
        """Entries after the last page the user opened (the home stash)."""
        return self._entries[self._visited:]

    def _view_pages(self) -> dict[int, Page]:
        return self._filtered_pages if self._filter else self._pages

    def _view_entries(self) -> list[Entry]:
        return self._filtered if self._filter else self._entries

    @property
    def shown_entries(self) -> list[Entry]:
        """The entries of the page on screen, as they are held now."""
        page = self._view_pages().get(self._current_page)
        return self._view_entries()[page.start:page.stop] if page else []

    def visible_ids(self) -> list[str]:
        """Ids of every row of the shown set (all pages), in order."""
        return [e["id"] for e in self._view_entries() if e.get("id")]

    def page_of(self, vid: str | None) -> int | None:
        """The page of the shown set that holds this id."""
        return self._page_holding({"id": vid}) if vid else None

    def _page_holding(self, entry: Entry | None) -> int | None:
        if entry is None:
            return None
        index = self._index_of(entry)
        return None if index is None else self._page_at(index)

    def _index_of(self, entry: Entry) -> int | None:
        """The position of this row in the shown set."""
        return next((i for i, held in enumerate(self._view_entries()) if _same(held, entry)), None)

    def _page_at(self, index: int) -> int | None:
        return next((n for n, page in self._view_pages().items() if index < page.stop), None)

    def add_entries(self, entries: list[Entry], *, evict: bool = True) -> None:
        """Append ``entries`` without the ids already held; a short last page fills up, on screen too.

        With ``evict`` the start of a list over the memory bound is dropped, never the pages around the cursor.
        """
        fresh = []
        for entry in entries:
            if vid := entry.get("id", ""):
                if vid in self._seen_ids:
                    continue
                self._seen_ids.add(vid)
            fresh.append(entry)
        self._entries += fresh
        self._rebuild_filtered()
        self._paginate()
        if evict:
            self._drop_start()
        self._keep_place()
        logger.debug("video_list: added %d entries, %d pages", len(fresh), len(self._pages))

    def _paginate(self) -> None:
        self._height = self._list_height()
        first = 1 + -(-self._dropped // self.page_size)
        self._pages = dict(enumerate(self._cut(self._entries, grouped=True), first))
        self._filtered_pages = dict(enumerate(self._cut(self._filtered, grouped=False), 1)) if self._filter else {}

    def _cut(self, entries: list[Entry], *, grouped: bool) -> list[Page]:
        """The pages of ``entries`` for ``_height`` rows; ``grouped``: with the day headers, if the view has any."""
        return paginate(entries, self._height, self._group_by if grouped else None)

    def _rebuild_filtered(self) -> None:
        self._filtered = self._matcher(self._entries, self._filter) if self._filter else []

    def _set_entries(self, entries: list[Entry]) -> None:
        self._entries = list(entries)
        self._seen_ids = {e["id"] for e in entries if e.get("id")}
        self._dropped = 0
        self._visited = min(self._visited, len(entries))
        self._rebuild_filtered()
        self._paginate()

    def _drop_start(self) -> None:
        """Forget whole pages from the start until the bound holds, keeping some behind the page in view."""
        excess = len(self._entries) - _MAX_ENTRIES_IN_MEMORY
        if excess <= 0:
            return
        current = self._current_page
        if self._filter:
            anchor = next((i for i, e in enumerate(self._entries) if self._anchor and _same(e, self._anchor)), 0)
            current = next(n for n, page in self._pages.items() if anchor < page.stop)
        keep = self._pages.get(current - PAGES_KEPT_BEHIND)
        if keep is None or not keep.start:
            return
        cut = min((p.start for p in self._pages.values() if p.start >= excess), default=keep.start)
        cut = min(cut, keep.start)
        self._seen_ids.difference_update(e.get("id", "") for e in self._entries[:cut])
        del self._entries[:cut]
        self._dropped += cut
        self._visited = max(0, self._visited - cut)
        self._paginate()

    def held_state(self) -> dict[str, Any]:
        """Everything the panel of another look needs to go on from here (``adopt``)."""
        state = {name: getattr(self, name) for name in _HELD}
        message = self._message.content if self._message.display else None
        return state | {
            "selected": self.selected_entry, "breadcrumb": self._breadcrumb.content,
            "message": message, "filter_shown": bool(self._filter_bar.display),
        }

    def adopt(self, state: dict[str, Any]) -> None:
        """Go on from the ``held_state`` of a panel of another look: the same rows, marks, filter and selected video."""
        for name in _HELD:
            setattr(self, name, state[name])
        with self._filter_bar.prevent(Input.Changed):
            self._filter_bar.value = self._filter
        self._filter_bar.display = state["filter_shown"]
        self._breadcrumb.update(state["breadcrumb"])
        self._rebuild_filtered()
        self._paginate()
        if state["message"] is not None or not self._view_entries():
            self._show_message(state["message"] or "")
            return
        selected = state["selected"] or {}
        self.load_page(self._page_holding(selected) or self.first_page, focus_id=selected.get("id"))

    def _replace_held(self, vid_id: str, entry: Entry) -> None:
        for i, held in enumerate(self._entries):
            if held.get("id") == vid_id:
                self._entries[i] = entry
                return
