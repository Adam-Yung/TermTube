from __future__ import annotations

import os
from collections.abc import Callable
from functools import partial

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.events import DescendantFocus
from textual.screen import Screen
from textual.widgets import Input, ListItem, ListView, Static

from src.strings import text as tr
from src.tui.screens.mixins.app_pages import AppPagesMixin
from src.tui.screens.mixins.settings_actions import SettingsActionsMixin
from src.tui.screens.quality_modal import QualityModal
from src.tui.settings_fields import (
    CUSTOM_TERMINAL,
    FIELDS,
    SECTIONS,
    Field,
    Refused,
    browser_options,
    terminal_options,
)
from src.tui.widgets.settings_rows import BAD, FAINT, GOOD, WARN, SectionHeading, SectionItem, SettingRow, SettingsList

_WHILE_EDITING = frozenset({"close"})
_WHILE_FINDING = frozenset({"close", "switch_pane", "cursor_down"})


class SettingsScreen(SettingsActionsMixin, AppPagesMixin, Screen[None]):
    """Settings as a page: sections on the left, the current section's rows on the right. Every change is saved at once.

    All rows stay mounted; a section or a search only decides which are shown.
    """

    VERTICAL_BREAKPOINTS = [(0, "-short"), (32, "-tall")]
    BINDINGS = [
        Binding("escape", "close", "Close"),
        Binding("j,down", "cursor_down", show=False),
        Binding("k,up", "cursor_up", show=False),
        Binding("g", "cursor_ends(True)", show=False),
        Binding("G", "cursor_ends(False)", show=False),
        Binding("l,right", "focus_rows", show=False),
        Binding("h,left", "focus_menu", show=False),
        Binding("tab,shift+tab", "switch_pane", show=False),
        Binding("H", "step_section(-1)", show=False),
        Binding("L", "step_section(1)", show=False),
        Binding("space", "activate", show=False),
        Binding("backspace", "reset_default", show=False),
        Binding("slash", "find", show=False),
        Binding("?", "help", show=False),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._section = ""
        self._editing: SettingRow | None = None
        self._armed: SettingRow | None = None

    def compose(self) -> ComposeResult:
        config = self.app.config
        items: list[ListItem] = []
        for section in SECTIONS:
            items.append(SectionHeading(section))
            items += [SettingRow(f, config) for f in FIELDS if f.section == section]
        with Horizontal(id="settings-top"):
            yield Static(tr("settings_screen.title"), id="settings-title", markup=False)
            yield Static(str(config.path), id="settings-path", markup=False)
        with Horizontal(id="settings-main"):
            with Vertical(id="settings-side"):
                yield Input(id="settings-find", placeholder=tr("settings_screen.find"), compact=True)
                yield ListView(*[SectionItem(s) for s in SECTIONS], id="settings-menu", classes="settings-pane")
            with Vertical(id="settings-body"):
                yield Static("", id="settings-no-match", markup=False)
                yield SettingsList(*items, id="settings-list", classes="settings-pane", initial_index=None)
        yield Static("", id="settings-hint", markup=True)

    def on_mount(self) -> None:
        self._refresh_rows()
        self._show_section(SECTIONS[0])
        self._menu.focus()

    @property
    def _menu(self) -> ListView:
        return self.query_one("#settings-menu", ListView)

    @property
    def _list(self) -> ListView:
        return self.query_one("#settings-list", ListView)

    @property
    def _find(self) -> Input:
        return self.query_one("#settings-find", Input)

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        """A text field keeps every key but the ones that leave it."""
        if self._editing:
            return action in _WHILE_EDITING
        if isinstance(self.focused, Input):
            return action in _WHILE_FINDING
        return True

    def _show_section(self, section: str) -> None:
        """Show one section, ending a search."""
        with self.prevent(Input.Changed):
            self._find.value = ""
        self.remove_class("-no-match")
        self._section = section
        self._menu.index = SECTIONS.index(section)
        self._show_items(partial(_in_section, section))

    def _show_items(self, wanted: Callable[[ListItem], bool]) -> None:
        """Show what ``wanted`` accepts, the cursor on the first. Hidden rows are disabled, so it skips them."""
        self._settle_row()
        items = self._list
        items.index = None
        for item in items.children:
            item.display = wanted(item)
            fixed = isinstance(item, SectionHeading) or (isinstance(item, SettingRow) and item.fld.kind == "info")
            item.disabled = fixed or not item.display
        items.index = next((n for n, item in enumerate(items.children) if not item.disabled), None)
        items.scroll_home(animate=False)

    def _settle_row(self) -> None:
        """Forget a half-typed value and a clear action waiting for its second Enter."""
        editing, self._editing = self._editing, None
        armed, self._armed = self._armed, None
        if editing:
            editing.end_edit()
            editing.quiet()
        if armed:
            armed.quiet()

    def on_list_view_highlighted(self, event: ListView.Highlighted) -> None:
        if event.list_view.id == "settings-menu":
            index = event.list_view.index  # the item in the message can be an older one
            if index is not None and (SECTIONS[index] != self._section or self._find.value):
                self._show_section(SECTIONS[index])
            return
        self._settle_row()
        for row in self._list.query(SettingRow):
            if row.has_class("-answered") and row is not event.item:
                row.remove_class("-answered")
                row.quiet()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        if isinstance(event.item, SettingRow):
            self._activate(event.item)
        else:
            self.action_focus_rows()

    def on_descendant_focus(self, event: DescendantFocus) -> None:
        """Focus going elsewhere drops an open edit; losing the terminal's focus does not come here, so it keeps it."""
        if not (self._editing and event.widget is self._editing.editor) and event.widget is not self._list:
            self._settle_row()
        self._show_hint()

    def _show_hint(self) -> None:
        if self._editing:
            name = "edit"
        elif self._find.has_focus:
            name = "find"
        else:
            name = "menu" if self._menu.has_focus else "rows"
        self.query_one("#settings-hint", Static).update(tr(f"settings_screen.hint_{name}"))

    def action_focus_rows(self) -> None:
        if self._list.index is not None:
            self._list.focus()

    def action_focus_menu(self) -> None:
        self._clear_find()
        self._menu.focus()

    def action_switch_pane(self) -> None:
        if self._list.has_focus:
            self.action_focus_menu()
        else:
            self.action_focus_rows()

    def action_step_section(self, step: int) -> None:
        self._show_section(SECTIONS[(SECTIONS.index(self._section) + step) % len(SECTIONS)])

    def action_cursor_down(self) -> None:
        if self._find.has_focus:
            self.action_focus_rows()
        else:
            self._pane().action_cursor_down()

    def action_cursor_up(self) -> None:
        self._pane().action_cursor_up()

    def action_cursor_ends(self, first: bool) -> None:
        pane = self._pane()
        usable = [n for n, item in enumerate(pane.children) if not item.disabled]
        if usable:
            pane.index = usable[0 if first else -1]

    def _pane(self) -> ListView:
        return self._list if self._list.has_focus else self._menu

    def action_find(self) -> None:
        self._find.focus()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input is not self._find:
            return
        words = event.value.lower().split()
        if not words:
            self._show_section(self._section)
            return
        self._menu.index = None
        found = [f for f in FIELDS if all(w in f.searchable for w in words)]
        self._show_items(partial(_is_found, found))
        self.set_class(not found, "-no-match")
        self.query_one("#settings-no-match", Static).update(tr("settings_screen.no_match", query=event.value.strip()))

    def _clear_find(self) -> None:
        """Back to the section that was open before the search."""
        if self._find.value:
            self._show_section(self._section)

    def action_activate(self) -> None:
        row = self._row()
        if row:
            self._activate(row)
        else:
            self.action_focus_rows()

    def _row(self) -> SettingRow | None:
        """The row the keys act on; None while the side menu has the focus."""
        row = self._list.highlighted_child if self._list.has_focus else None
        return row if isinstance(row, SettingRow) else None

    def _activate(self, row: SettingRow) -> None:
        fld, config = row.fld, self.app.config
        if fld.kind == "bool":
            self._commit(row, not fld.read(config))
        elif fld.kind == "choice":
            self._pick(row)
        elif fld.kind in ("text", "int"):
            self._begin_edit(row, fld.show(config))
        elif fld.kind == "action":
            self._run_action(row)

    def _answer(self, row: SettingRow, message: str, color: str, *, keep_note: bool = False) -> None:
        """Say something in ``row``; it stays until the cursor moves to another row."""
        if row.is_attached:  # a worker can answer after the page closed
            row.add_class("-answered")
            row.say(message, color, keep_note=keep_note)

    def _commit(self, row: SettingRow, value: object) -> None:
        self.app.config.set(row.fld.key, value)
        self._persist(row, tr("settings_screen.saved"))

    def action_reset_default(self) -> None:
        row = self._row()
        if row and row.fld.stored:
            self.app.config.reset(row.fld.key)
            self._persist(row, tr("settings_screen.reset"))

    def _persist(self, row: SettingRow, verb: str) -> None:
        if self.app.config.save():
            self._answer(row, verb, GOOD, keep_note=True)
        else:
            self._answer(row, tr("settings_screen.save_failed"), BAD)
        if row.fld.key == "theme":
            self._apply_theme()
        if row.fld.key == "scroll_speed":
            self.app.apply_scroll_speed()
        self._refresh_rows()

    def _refresh_rows(self) -> None:
        changed = {f.section for f in FIELDS if f.changed(self.app.config)}
        for row in self._list.query(SettingRow):
            row.refresh_value()
        for item in self._menu.query(SectionItem):
            item.mark(item.section in changed)

    def _pick(self, row: SettingRow) -> None:
        """Choose from the row's values; the browser and terminal rows list what this machine has."""
        fld = row.fld
        listed = {"browser": browser_options, "terminal": terminal_options}.get(fld.key)
        options = listed() if listed else fld.options
        self.app.push_screen(
            QualityModal(
                choices=[(label, value) for value, label in options],
                title=fld.label,
                current=str(fld.read(self.app.config)),
            ),
            partial(self._on_choice, row),
        )

    def _on_choice(self, row: SettingRow, value: str | None) -> None:
        if value == CUSTOM_TERMINAL:
            current = str(row.fld.read(self.app.config))
            self._begin_edit(row, current if os.path.isabs(current) else "")
        elif value is not None:
            self._commit(row, value)

    def _begin_edit(self, row: SettingRow, value: str) -> None:
        self._editing = row
        row.quiet()
        row.begin_edit(value)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        row = self._editing
        if event.input is self._find:
            self.action_focus_rows()
        elif row and row.fld.parse:
            try:
                value = row.fld.parse(event.value)
            except Refused as exc:
                self._answer(row, str(exc), BAD)
                return
            self._end_edit()
            self._commit(row, value)

    def _end_edit(self) -> None:
        self._settle_row()
        self._list.focus()

    def _run_action(self, row: SettingRow) -> None:
        """Reload at once; a clear action runs only when the same row is activated twice."""
        if not row.fld.dangerous:
            self._reload(row)
        elif self._armed is not row:
            self._armed = row
            row.add_class("-armed")
            self._answer(row, tr("settings_screen.confirm", label=row.fld.label), WARN)
        else:
            self._settle_row()
            self._clear(row)

    def action_close(self) -> None:
        """Escape leaves one thing at a time: the edit, then the search, then the page."""
        row = self._editing
        if row:
            self._end_edit()
            self._answer(row, tr("settings_screen.cancelled"), FAINT, keep_note=True)
        elif self._find.value or self._find.has_focus:
            self.action_focus_menu()
        else:
            self.dismiss(None)


def _in_section(section: str, item: ListItem) -> bool:
    owner = item.fld.section if isinstance(item, SettingRow) else item.section
    return owner == section


def _is_found(found: list[Field], item: ListItem) -> bool:
    if isinstance(item, SettingRow):
        return item.fld in found
    return any(f.section == item.section for f in found)
