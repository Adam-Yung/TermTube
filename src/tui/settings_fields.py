"""The Settings screen's rows: what each setting is called, how it is read, and how a typed value is validated."""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path

from src.browsers import SUPPORTED_BROWSERS, detect_installed_browsers, get_browser_label
from src.config import Config, default_setting
from src.downloads import check_template
from src.strings import text as t
from src.terminals import AUTO, detect_installed, usable

SB_CATEGORIES = (
    "sponsor", "selfpromo", "interaction", "intro", "outro", "preview", "filler", "music_offtopic", "poi_highlight",
)
MIN_HISTORY, MAX_HISTORY = 50, 5000
MIN_TTL, MAX_TTL = 60, 30 * 86400


class Refused(ValueError):
    """A typed value was rejected; the message is the one-line reason shown to the user."""


@dataclass(frozen=True)
class Field:
    key: str
    label: str
    kind: str  # bool | choice | text | int | action | info
    section: str
    read: Callable[[Config], object] | None = None
    options: list[tuple[str, str]] = field(default_factory=list)
    parse: Callable[[str], object] | None = None
    note: str = ""

    @property
    def stored(self) -> bool:
        """It is a key of the config file: it has a default to compare with and to go back to."""
        return self.kind not in ("action", "info")

    @property
    def dangerous(self) -> bool:
        """It deletes something that cannot be brought back."""
        return self.key.startswith("clear_")

    @property
    def searchable(self) -> str:
        return f"{self.section} {self.label} {self.note} {self.key}".lower()

    def show(self, config: Config) -> str:
        return self._format(self.read(config) if self.read else None)

    def show_default(self) -> str:
        return self._format(default_setting(self.key))

    def changed(self, config: Config) -> bool:
        return self.stored and config.get(self.key) != default_setting(self.key)

    def _format(self, value: object) -> str:
        if self.kind == "bool":
            return t("settings_fields.on") if value else t("settings_fields.off")
        if isinstance(value, list):
            return ", ".join(value)
        if self.kind == "choice":
            return _short(dict(self.options).get(str(value), str(value)))
        return "" if value is None else str(value)


def _short(label: str) -> str:
    """A picker label without its explanation: ``720p  — HD`` is ``720p``."""
    return " ".join(label.partition("—")[0].split())


def parse_dir(text: str) -> str:
    """A directory downloads can be written to: it exists and is writable, or can be created under one that is."""
    text = text.strip()
    if not text:
        raise Refused(t("settings_fields.dir_empty"))
    path = Path(text).expanduser()
    if not path.is_absolute():
        raise Refused(t("settings_fields.dir_relative"))
    probe = path
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    if not probe.is_dir():
        raise Refused(t("settings_fields.dir_is_file", path=probe))
    if not os.access(probe, os.W_OK | os.X_OK):
        raise Refused(t("settings_fields.dir_not_writable", path=probe))
    return text


def parse_template(text: str) -> str:
    text = text.strip()
    try:
        check_template(text)
    except RuntimeError:
        raise Refused(t("settings_fields.template_invalid")) from None
    return text


def _parse_bounded(low: int, high: int, unit: str, text: str) -> int:
    try:
        value = int(text.strip())
    except ValueError:
        raise Refused(t("settings_fields.int_not_number")) from None
    if not low <= value <= high:
        raise Refused(t("settings_fields.int_range", low=low, high=high, unit=unit))
    return value


def parse_int(low: int, high: int, unit: str = "") -> Callable[[str], int]:
    return partial(_parse_bounded, low, high, unit)


def parse_categories(text: str) -> list[str]:
    cats = text.replace(",", " ").split()
    if not cats:
        raise Refused(t("settings_fields.categories_empty"))
    unknown = [c for c in cats if c not in SB_CATEGORIES]
    if unknown:
        known = ", ".join(SB_CATEGORIES)
        raise Refused(t("settings_fields.categories_unknown", unknown=", ".join(unknown), known=known))
    return list(dict.fromkeys(cats))


CUSTOM_TERMINAL = "custom"


def terminal_options() -> list[tuple[str, str]]:
    """The picker's rows: auto, the installed terminals, then typing a path."""
    found = [(term.name, term.label) for term in detect_installed()]
    return [(AUTO, t("settings_fields.terminal_auto")), *found, (CUSTOM_TERMINAL, t("settings_fields.terminal_custom"))]


BROWSER_OPTS = [("auto", t("settings_fields.browser_auto")), ("none", t("settings_fields.browser_off"))]


def browser_options() -> list[tuple[str, str]]:
    """The picker's rows: auto, none, the installed browsers, then the supported ones that were not found."""
    detected = [(b["name"], b["label"]) for b in detect_installed_browsers()]
    found = dict(detected)
    return BROWSER_OPTS + detected + [
        (name, t("settings_fields.browser_not_found", name=get_browser_label(name)))
        for name in SUPPORTED_BROWSERS
        if name not in found
    ]


def parse_terminal(text: str) -> str:
    text = text.strip()
    if not usable(text):
        raise Refused(t("settings_fields.terminal_unusable"))
    return text


def browser_status(config: Config) -> str:
    browser = config.resolved_browser()
    if browser:
        return t("settings_fields.browser_in_use", browser=browser)
    if str(config.get("browser", "auto")).lower() == "none":
        return t("settings_fields.browser_none")
    return t("settings_fields.browser_missing")


_SECTION_IDS = ("display", "playback", "downloads", "history", "cache", "account", "app")
SECTIONS = tuple(t(f"settings_fields.section_{name}") for name in _SECTION_IDS)
DISPLAY, PLAYBACK, DOWNLOADS, HISTORY, CACHE, ACCOUNT, APP = SECTIONS
SECTION_ABOUT = {t(f"settings_fields.section_{name}"): t(f"settings_fields.about_{name}") for name in _SECTION_IDS}

THEME_OPTS = [(name, t(f"settings_fields.theme_{name}")) for name in ("crimson", "amber", "ocean", "midnight")]
QUALITY_OPTS = [(name, t(f"settings_fields.quality_{name}")) for name in ("best", "1080", "720", "480", "360")]
LOOK_OPTS = [(name, t(f"settings_fields.look_{name}")) for name in ("classic", "modern")]
CARD_SIZE_OPTS = [(name, t(f"settings_fields.cards_{name}")) for name in ("comfortable", "compact")]
SPEED_OPTS = [(name, t(f"settings_fields.speed_{name}")) for name in ("slow", "normal", "fast")]
THUMB_OPTS = [(name, t(f"settings_fields.thumb_{name}")) for name in ("auto", "symbols")]


def _field(key: str, kind: str, section: str, read: Callable[[Config], object] | None = None, *,
           parse: Callable[[str], object] | None = None, options: list[tuple[str, str]] | None = None,
           note: bool = True) -> Field:
    """A ``Field`` whose label and, unless ``note=False``, explanation are looked up in strings.json by its key."""
    name = key.replace(".", "_")
    return Field(
        key, t(f"settings_fields.field_{name}"), kind, section, read, options=options or [], parse=parse,
        note=t(f"settings_fields.note_{name}") if note else "",
    )


def _ttl(name: str, label: str) -> Field:
    return Field(
        f"cache_ttl.{name}", t("settings_fields.ttl_label", name=label), "int", CACHE,
        lambda c: c.cache_ttl(name), parse=parse_int(MIN_TTL, MAX_TTL, t("settings_fields.seconds_unit")),
        note=t(f"settings_fields.note_ttl_{name}"),
    )


FIELDS: list[Field] = [
    _field("resume_playback", "bool", PLAYBACK, lambda c: c.resume_playback_enabled),
    _field("prefer_av1", "bool", PLAYBACK, lambda c: c.prefer_av1),
    _field("sponsorblock.enabled", "bool", PLAYBACK, lambda c: c.sponsorblock_enabled),
    _field("sponsorblock.auto_skip", "bool", PLAYBACK, lambda c: c.sponsorblock_auto_skip),
    _field("sponsorblock.categories", "text", PLAYBACK, lambda c: c.sponsorblock_categories, parse=parse_categories),

    _field("preferred_quality", "choice", DOWNLOADS, lambda c: c.preferred_quality, options=QUALITY_OPTS),
    _field("video_dir", "text", DOWNLOADS, lambda c: c.get("video_dir"), parse=parse_dir),
    _field("audio_dir", "text", DOWNLOADS, lambda c: c.get("audio_dir"), parse=parse_dir),
    _field("video_format", "text", DOWNLOADS, lambda c: c.video_format, parse=parse_template),
    _field("audio_format", "text", DOWNLOADS, lambda c: c.audio_format, parse=parse_template),
    _field("local_show_hidden", "bool", DOWNLOADS, lambda c: c.local_show_hidden),

    _field("history", "bool", HISTORY, lambda c: c.history_enabled),
    _field("history_max", "int", HISTORY, lambda c: c.history_max, parse=parse_int(MIN_HISTORY, MAX_HISTORY)),
    _field("search_history", "bool", HISTORY, lambda c: c.search_history_enabled),
    _field("search_suggestions", "bool", HISTORY, lambda c: c.search_suggestions_enabled),
    _field("clear_history", "action", HISTORY),
    _field("clear_search_history", "action", HISTORY),

    _ttl("home", t("settings_fields.ttl_home")),
    _ttl("search", t("settings_fields.ttl_search")),
    _ttl("metadata", t("settings_fields.ttl_metadata")),
    _field("clear_cache", "action", CACHE),

    _field("browser", "choice", ACCOUNT, lambda c: c.get("browser", "auto"), options=BROWSER_OPTS),
    _field("resolved_browser", "info", ACCOUNT, browser_status, note=False),
    _field("cookie_prewarm", "bool", ACCOUNT, lambda c: c.cookie_prewarm),

    _field("look", "choice", DISPLAY, lambda c: c.look, options=LOOK_OPTS),
    _field("card_size", "choice", DISPLAY, lambda c: c.card_size, options=CARD_SIZE_OPTS),
    _field("pageless", "bool", DISPLAY, lambda c: c.pageless),
    _field("scroll_speed", "choice", DISPLAY, lambda c: c.scroll_speed, options=SPEED_OPTS),
    _field("theme", "choice", DISPLAY, lambda c: c.theme, options=THEME_OPTS),
    _field("thumbnail_format", "choice", DISPLAY, lambda c: c.thumbnail_format,
          options=THUMB_OPTS),

    _field("terminal", "choice", APP, lambda c: c.terminal, parse=parse_terminal,
          options=[(AUTO, t("settings_fields.terminal_auto"))]),
    _field("reload", "action", APP),
]
