from __future__ import annotations

import os
from pathlib import Path

from textual import work
from textual.worker import get_current_worker

from src import local_files, logger
from src.entries import Entry
from src.strings import text
from src.tui.fmt import escape_markup, fmt_size
from src.tui.screens.mixins.list_tools import Removal
from src.tui.widgets.video_list import VideoListPanel

LOCAL_TAB = "local"
_TITLE_MAX = 40


def _ask(entries: list[Entry]) -> tuple[str, dict[str, str]]:
    """The `D` question: the files go for good after one yes (folder rows never reach it)."""
    size = fmt_size(sum(e.get("_size") or 0 for e in entries)) or text("library_delete.zero_size")
    if len(entries) == 1:
        title = escape_markup(entries[0]["title"][:_TITLE_MAX])
        question = text("local_tab.delete_one", title=title, size=size)
    else:
        question = text("local_tab.delete_many", count=len(entries), size=size)
    return text("list_tools.confirm", question=question), {"y": ""}


class LocalTabMixin:
    """The Local tab: one folder on disk as rows. Folder rows open in place; Backspace and the `..` row go up.

    The listing runs on the loader thread (``_source_loader`` maps the tab here). The lengths of the files on the page
    in view are read here in the background; ``DetailFocusMixin`` reads the highlighted file's other details. Needs
    ``_ui``, ``_adopt_loader_session``, ``_load_view``, ``_feed_session``, ``_current_tab``, ``_list``,
    ``_rail_focused`` and ``_hint``.
    """

    def _init_local_tab(self) -> None:
        self._local_dir = local_files.launch_dir()
        self._local_rows: list[Entry] = []
        self._local_focus: str | None = None

    def _load_local(self, panel: VideoListPanel) -> None:
        session = self._feed_session
        show_hidden = self.app.config.local_show_hidden
        listing = local_files.list_folder(
            self._local_dir, cancelled=lambda: session != self._feed_session, show_hidden=show_hidden
        )
        self._ui(self._show_local, panel, listing)

    def _show_local(self, panel: VideoListPanel, listing: local_files.Listing) -> None:
        self._local_rows = listing.entries
        panel.set_breadcrumb(escape_markup(str(self._local_dir)))
        if listing.error:
            self._hint(listing.error)
        if not listing.entries:
            panel.set_empty_message(text("local_tab.empty"))
            return
        panel.add_entries(1, listing.entries, evict=False)
        index = next((i for i, e in enumerate(listing.entries) if e["id"] == self._local_focus), 0)
        panel.load_page(index // panel.page_size + 1, focus_id=self._local_focus, focus=not self._rail_focused())
        panel.finish_loading()

    def on_video_list_panel_page_shown(self) -> None:
        """Read the lengths that the page now in view still lacks."""
        if self._current_tab != LOCAL_TAB:
            return
        rows = [e for e in self._list().shown_entries if local_files.is_local_id(e["id"]) and not e.get("duration")]
        if rows:
            self._local_lengths_worker(rows, self._feed_session)

    @work(thread=True, exclusive=True, group="local_lengths")
    def _local_lengths_worker(self, rows: list[Entry], session: int) -> None:
        """One ffprobe at a time, in list order; ends at the next file when another page or view is shown."""
        from src import local_media

        worker = get_current_worker()
        self._adopt_loader_session(session)
        for entry in rows:
            if worker.is_cancelled or session != self._feed_session:
                return
            if seconds := local_media.length(entry):
                self._ui(self._show_local_length, entry["id"], seconds)

    def _show_local_length(self, row_id: str, seconds: int) -> None:
        """On the row as it is held now: its other details may have arrived meanwhile."""
        panel = self._list()
        held = next((e for e in panel.visited_entries() if e["id"] == row_id), None)
        if held:
            panel.update_entry_by_id(row_id, {**held, "duration": seconds})

    def _open_local_search(self) -> None:
        """``/`` on this tab: fuzzy search under the current folder; the modules load only now."""
        from src.tui.screens.local_search_modal import LocalSearchModal

        modal = LocalSearchModal(Path(self._local_dir), self.app.config.local_show_hidden)
        self.app.push_screen(modal, self._on_local_pick)

    def _on_local_pick(self, path: str | None) -> None:
        """Open a picked folder, or the folder of a picked file with the cursor on the file."""
        if not path:
            return
        if os.path.isdir(path):
            self._open_folder({"_local_path": path})
            return
        self._local_focus = local_files.file_row_id(path)
        self._local_dir = Path(path).parent
        logger.info("local search jump")
        self._load_view(LOCAL_TAB)

    def _open_folder(self, entry: Entry) -> None:
        """Show the folder of a folder row; going up lands on the folder just left."""
        target = Path(entry["_local_path"])
        self._local_focus = local_files.folder_row(str(self._local_dir), "")["id"] if entry.get("_is_parent") else None
        self._local_dir = target
        logger.info("local folder changed")
        self._load_view(LOCAL_TAB)

    def _local_up(self) -> None:
        """From ``_local_dir``, not the rows: those still show the previous folder while the next one loads."""
        current = Path(self._local_dir)
        if current.parent == current:
            self._hint(text("local_tab.at_root"), "information")
        else:
            self._open_folder({"title": "..", "_local_path": str(current.parent), "_is_parent": True})

    def _local_removal(self) -> Removal:
        return Removal(remove=self._delete_local, restore=lambda _entries: None, reload=lambda: list(self._local_rows),
                       noun="file", ask=_ask, permanent=True)

    def _delete_local(self, entries: list[Entry], _choice: str) -> list[Entry]:
        gone: list[Entry] = []
        for entry in entries:
            reason = local_files.delete_file(entry)
            if reason:
                self._hint(text("local_tab.delete_refused", title=entry["title"][:_TITLE_MAX], reason=reason))
            else:
                gone.append(entry)
        ids = {e["id"] for e in gone}
        self._local_rows = [e for e in self._local_rows if e["id"] not in ids]
        return gone
