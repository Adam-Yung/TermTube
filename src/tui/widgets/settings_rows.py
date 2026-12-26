"""What the Settings page is made of: the side menu's entries, a section's heading and one row per setting."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.content import Content
from textual.events import Click
from textual.widgets import Input, ListItem, ListView, Static

from src.config import Config
from src.strings import text as tr
from src.tui.settings_fields import SECTION_ABOUT, Field

GOOD, WARN, BAD, FAINT, CHANGED = "#7ccf7c", "#ddc800", "#ff6b6b", "#777777", "#b3a540"


class SectionItem(ListItem):
    """A section in the side menu; the dot says that something in it differs from its default."""

    def __init__(self, section: str) -> None:
        super().__init__(classes="settings-item")
        self.section = section

    def compose(self) -> ComposeResult:
        yield Static(self.section, markup=False)

    def mark(self, changed: bool) -> None:
        self.query_one(Static).update(Content.assemble(self.section, (" •", CHANGED) if changed else ""))


class SectionHeading(ListItem):
    """The title over a section's rows. Disabled, so the cursor skips it."""

    def __init__(self, section: str) -> None:
        super().__init__(classes="settings-heading", disabled=True)
        self.section = section

    def compose(self) -> ComposeResult:
        yield Static(self.section, classes="settings-heading-title", markup=False)
        yield Static(SECTION_ABOUT[self.section], classes="settings-heading-about", markup=False)


class SettingRow(ListItem):
    """One setting: its name, its value (or the text field changing it) and the line that explains it."""

    def __init__(self, fld: Field, config: Config) -> None:
        super().__init__(classes="settings-item settings-row", disabled=fld.kind == "info")
        self.fld = fld
        self._config = config
        self.set_class(fld.dangerous, "-danger")

    def compose(self) -> ComposeResult:
        yield Static(self.fld.label, classes="settings-label", markup=False)
        yield Static(self._value(), classes="settings-value")
        if self.fld.parse:
            yield Input(classes="settings-input", compact=True)
        if self.fld.note:
            yield Static(self.fld.note, classes="settings-note", markup=False)

    def _value(self) -> Content:
        fld, value = self.fld, self.fld.show(self._config)
        if fld.kind == "action":
            return Content.styled(tr("settings_screen.run_twice" if fld.dangerous else "settings_screen.run"), FAINT)
        if fld.kind == "bool":
            on = bool(fld.read(self._config))
            shown = Content.styled(f"{'━━●' if on else '●━━'} {value}", "bold" if on else FAINT)
        else:
            shown = Content(f"{value} ▾" if fld.kind == "choice" else value)
        if not fld.changed(self._config):
            return shown
        return Content.assemble(shown, (tr("settings_screen.changed", default=fld.show_default()), CHANGED))

    def refresh_value(self) -> None:
        self.query_one(".settings-value", Static).update(self._value())

    def say(self, message: str, color: str, *, keep_note: bool = False) -> None:
        """Answer in the row itself: ``message`` takes the place of the explanation, or goes before it."""
        note = f" {self.fld.note}" if keep_note else ""
        self.query_one(".settings-note", Static).update(Content.assemble((message, color), note))

    def quiet(self) -> None:
        """Back to the explanation."""
        self.remove_class("-armed")
        self.query_one(".settings-note", Static).update(Content(self.fld.note))

    @property
    def editor(self) -> Input:
        return self.query_one(Input)

    def begin_edit(self, value: str) -> None:
        self.add_class("-editing")
        self.editor.value = value
        self.editor.focus()

    def end_edit(self) -> None:
        self.remove_class("-editing")

    def on_click(self, event: Click) -> None:
        """A click into the open text field places its cursor; it does not select the row again."""
        if self.has_class("-editing"):
            event.prevent_default()
            event.stop()


class SettingsList(ListView):
    """The rows. Up and Down, which a text field passes on, move the cursor only while the list has the focus."""

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        return self.has_focus
