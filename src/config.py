"""User config (`~/.config/TermTube/config.yaml`) with defaults and validated accessors."""

from __future__ import annotations

import copy
from pathlib import Path

import yaml

from src import logger
from src.plat import get_config_dir
from src.strings import text

_DEFAULT_CONFIG_PATH = get_config_dir() / "config.yaml"
_THEMES = ("crimson", "amber", "ocean", "midnight")
_THUMBNAIL_FORMATS = ("auto", "symbols")
_DEFAULT_SB_CATEGORIES = ["sponsor", "selfpromo"]
_SECTIONS = ("cache_ttl", "sponsorblock")

DEFAULT_CONFIG: dict = {
    "browser": "auto",
    "video_dir": str(Path.home() / "Documents" / "TermTube" / "Video"),
    "audio_dir": str(Path.home() / "Documents" / "TermTube" / "Audio"),
    "video_format": "%(title)s_%(uploader)s.%(ext)s",
    "audio_format": "%(title)s_%(uploader)s.%(ext)s",
    "preferred_quality": "best",
    "cache_ttl": {
        "home": 3600,
        "home_revalidate": 600,
        "subscriptions": 3600,
        "yt_history": 600,
        "yt_watchlater": 600,
        "search": 1800,
        "metadata": 86400,
    },
    "thumbnail_format": "auto",
    "insecure_thumbnails": False,
    "theme": "crimson",
    "look": "modern",
    "card_size": "comfortable",
    "scroll_speed": "normal",
    "pageless": False,
    "terminal": "auto",
    "thumbnail_warning_dismissed": False,
    "sponsorblock": {
        "enabled": True,
        "auto_skip": True,
        "categories": list(_DEFAULT_SB_CATEGORIES),
    },
    "cookie_prewarm": True,
    "prefer_av1": False,
    "resume_playback": True,
    "history": True,
    "history_max": 500,
    "search_history": True,
    "search_suggestions": True,
    "local_show_hidden": False,
}


def default_setting(key: str) -> object:
    """The built-in value of ``key``; ``section.name`` reaches into the nested sections. Not to be changed in place."""
    container, name = _slot_in(DEFAULT_CONFIG, key)
    return container[name]


def default_cache_ttl(key: str) -> int:
    """The built-in cache time of ``key``; one hour for a feed that has no setting."""
    return DEFAULT_CONFIG["cache_ttl"].get(key, 3600)


class Config:
    def __init__(self, path: str | None = None, *, create: bool = True) -> None:
        self._data: dict = {}
        self.path = Path(path) if path else _DEFAULT_CONFIG_PATH
        # Outside ``_data`` so that no save can write it: incognito ends with the process.
        self.incognito = False

        self._apply(self._read())
        if create and not self.path.exists():
            self.save()

    def _read(self) -> dict:
        """The file's settings; ``{}`` when it does not exist. Raises OSError, ValueError or yaml.YAMLError."""
        if not self.path.exists():
            return {}
        with open(self.path, encoding="utf-8") as f:
            loaded = yaml.safe_load(f) or {}
        if not isinstance(loaded, dict):
            raise ValueError(text("config.not_a_mapping"))
        return loaded

    def _apply(self, loaded: dict) -> None:
        """Replace every setting with defaults overlaid by ``loaded``; the nested sections are overlaid key by key."""
        data = dict(DEFAULT_CONFIG)
        for section in _SECTIONS:
            data[section] = copy.deepcopy(DEFAULT_CONFIG[section])
            if isinstance(loaded.get(section), dict):
                data[section].update(loaded[section])
        data.update({k: v for k, v in loaded.items() if k not in _SECTIONS})
        data.pop("cookies_file", None)
        self._data = data

    def reload(self) -> str | None:
        """Re-read the file. None on success; else a one-line reason, and the settings in memory stay as they were."""
        try:
            loaded = self._read()
        except (OSError, ValueError, yaml.YAMLError) as exc:
            return (str(exc).strip().splitlines() or [type(exc).__name__])[0]
        if not self.path.exists():
            return text("config.missing")
        self._apply(loaded)
        return None

    def resolved_browser(self) -> str | None:
        """The browser whose cookies are used (``auto`` = first detected); None for ``none`` or nothing found."""
        from src.cookies import resolve_browser
        return resolve_browser(self)

    @property
    def browser(self) -> str:
        return self._data.get("browser", "auto")

    @property
    def video_dir(self) -> Path:
        return Path(self._data["video_dir"]).expanduser()

    @property
    def audio_dir(self) -> Path:
        return Path(self._data["audio_dir"]).expanduser()

    @property
    def video_format(self) -> str:
        return self._data["video_format"]

    @property
    def audio_format(self) -> str:
        return self._data["audio_format"]

    @property
    def preferred_quality(self) -> str:
        return str(self._data.get("preferred_quality", "best"))

    @property
    def thumbnail_format(self) -> str:
        fmt = self._data.get("thumbnail_format", "auto")
        return fmt if fmt in _THUMBNAIL_FORMATS else "auto"

    @property
    def insecure_thumbnails(self) -> bool:
        """True only for a literal ``true``; a quoted or malformed value stays off."""
        return self._data.get("insecure_thumbnails") is True

    @property
    def theme(self) -> str:
        t = self._data.get("theme", "crimson")
        return t if t in _THEMES else "crimson"

    @property
    def terminal(self) -> str:
        """What the desktop shortcut opens: ``auto``, a terminal's name, or a path (``terminals.commands``)."""
        value = self._data.get("terminal")
        return value.strip() if isinstance(value, str) and value.strip() else "auto"

    @property
    def history_enabled(self) -> bool:
        """False only for a literal ``false``: a typo must not silently stop recording."""
        return self._data.get("history") is not False

    @property
    def search_history_enabled(self) -> bool:
        return self._data.get("search_history") is not False

    @property
    def search_suggestions_enabled(self) -> bool:
        """On unless a literal ``false``: partial search text goes to Google while typing, so this is the opt-out."""
        return self._data.get("search_suggestions") is not False

    @property
    def look(self) -> str:
        """``classic`` for the list with details beside it; anything else is ``modern``, the thumbnail grid."""
        return "classic" if self._data.get("look") == "classic" else "modern"

    @property
    def card_size(self) -> str:
        """``compact`` for four Modern cards in a row; anything else is ``comfortable``, three larger ones."""
        return "compact" if self._data.get("card_size") == "compact" else "comfortable"

    @property
    def scroll_speed(self) -> str:
        """How fast the wheel and a trackpad move: ``slow``, ``fast``, and ``normal`` for anything else."""
        value = self._data.get("scroll_speed")
        return value if value in ("slow", "fast") else "normal"

    @property
    def pageless(self) -> bool:
        """True only for a literal ``true``: the Classic list without pages. Modern does not read it."""
        return self._data.get("pageless") is True

    @property
    def local_show_hidden(self) -> bool:
        """True only for a literal ``true``: hidden files stay out of the Local tab unless asked for."""
        return self._data.get("local_show_hidden") is True

    def _clamped(self, key: str, default: int, low: int, high: int) -> int:
        """An integer setting held inside ``low``..``high``; ``default`` for anything that is not an integer."""
        value = self._data.get(key)
        if isinstance(value, bool) or not isinstance(value, int):
            return default
        return min(high, max(low, value))

    @property
    def history_max(self) -> int:
        return self._clamped("history_max", 500, 50, 5000)

    @property
    def cookie_prewarm(self) -> bool:
        """Read the browser cookies in the background after first paint; only a literal ``false`` turns it off."""
        return self._data.get("cookie_prewarm") is not False

    @property
    def prefer_av1(self) -> bool:
        """True only for a literal ``true``: yt-dlp's own codec order, for machines that decode AV1 in hardware."""
        return self._data.get("prefer_av1") is True

    @property
    def resume_playback_enabled(self) -> bool:
        """On unless a literal ``false``: a typo must not silently drop where the user stopped."""
        return self._data.get("resume_playback") is not False

    @property
    def sponsorblock_enabled(self) -> bool:
        return bool(self._data.get("sponsorblock", {}).get("enabled", True))

    @property
    def sponsorblock_auto_skip(self) -> bool:
        return bool(self._data.get("sponsorblock", {}).get("auto_skip", True))

    @property
    def sponsorblock_categories(self) -> list[str]:
        cats = self._data.get("sponsorblock", {}).get("categories")
        if isinstance(cats, list):
            return cats
        return list(_DEFAULT_SB_CATEGORIES)

    def save(self) -> bool:
        """Merge current values into the file on disk, preserving unknown keys. Failures are logged, not raised.

        Returns False when nothing was written (read-only path, unparsable file on disk).
        """
        try:
            existing: dict = {}
            if self.path.exists():
                with open(self.path, encoding="utf-8") as f:
                    existing = yaml.safe_load(f) or {}
            existing.update({k: v for k, v in self._data.items() if k not in _SECTIONS})
            for section in _SECTIONS:
                existing[section] = self._data[section]
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as f:
                yaml.dump(existing, f, default_flow_style=False, allow_unicode=True)
        except Exception as exc:
            logger.warning("Config.save() failed: %s (path=%s)", exc, self.path)
            return False
        return True

    def cache_ttl(self, key: str) -> int:
        """Seconds the cache entry ``key`` stays fresh; a value that is not a whole number >= 0 reads as the default."""
        value = self._data["cache_ttl"].get(key)
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            return value
        return default_cache_ttl(key)

    def __getitem__(self, key: str):
        return self._data[key]

    def get(self, key: str, default=None):
        """Raw value; ``section.name`` reaches into ``cache_ttl`` and ``sponsorblock``. Not validated."""
        container, name = _slot_in(self._data, key)
        return container.get(name, default)

    def set(self, key: str, value) -> None:
        """Change a setting in memory (dotted keys reach ``sponsorblock`` and ``cache_ttl``); ``save()`` persists it."""
        container, name = _slot_in(self._data, key)
        container[name] = value

    def reset(self, key: str) -> None:
        """Put one setting back to its default, in memory."""
        self.set(key, copy.deepcopy(default_setting(key)))


def _slot_in(data: dict, key: str) -> tuple[dict, str]:
    section, _, name = key.partition(".")
    if name and section in _SECTIONS:
        return data[section], name
    return data, key
