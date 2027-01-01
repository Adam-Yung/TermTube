# src/config.py

The user's settings file, `~/.config/TermTube/config.yaml` (path from `plat.get_config_dir`). Decision: `docs/decisions/config.md`.

## Rules

- `Config.save()` is the only writer. It re-reads the file and merges, so keys this version does not know survive a save. Failures are
  logged and swallowed; a read-only config must not crash the UI.
- `cache_ttl(key)` returns the validated integer (non-negative, not a bool) else the key's own default from `DEFAULT_CONFIG` (`default_cache_ttl`; 3600 for a feed with no setting). `Cache` calls it on every read, so a changed setting applies at once.
- Defaults live in `DEFAULT_CONFIG`. On load, a file value replaces the default key by key. `cache_ttl` and `sponsorblock` merge one level
  deep so a partial override keeps the other defaults.
- A missing file is created on first construction, unless `create=False` (`--doctor`, which writes nothing).
- `insecure_thumbnails` is true only for a literal YAML `true`.
- `history_enabled` is false only for a literal `false`; `history_max` is an int clamped to 50..5000 (anything else reads as 500).
- Typed properties validate: unknown `theme` falls back to `crimson`, unknown `thumbnail_format` to `auto`, a non-list
  `sponsorblock.categories` to the default list. Raw access (`config["x"]`, `config.get`) does not validate.
- `cookies_file` from old configs is dropped on load. Auth now uses a browser only (see `docs/decisions/cookies-and-auth.md`).
- Callers change a setting with `config.set(key, value)` (memory only) and persist with `save()`, which returns False when nothing was written; nothing outside this module touches `_data`. `set`, `get` and `reset` take dotted keys for the two nested sections (`sponsorblock.enabled`, `cache_ttl.home`). The Settings page and the thumbnail warning dialog do this.
- `default_setting(key)` is the built-in value for a (dotted) key; the Settings page compares with it to mark what was changed. It hands out the live default, so callers must not change it in place.
- `reload()` re-reads the file: it returns None and replaces every setting (defaults overlaid by the file, so a key deleted from the file reads as its default), or returns a one-line reason and leaves memory alone (unreadable file, YAML error, a file that is not a mapping, a missing file).

`incognito` is a plain attribute, off at start and kept outside `_data`, so no save can write it. The settings properties do not fold it in:
the Settings page reads them and would show, then save, them as off. Each write site checks `incognito` itself.

## Keys

`thumbnail_format` values: `auto` and `symbols`. `auto` uses textual-image when it is installed and usable; `symbols` forces PIL half-block art (`docs/code/src/tui/widgets/thumbnail_widget.py.md`). Old configs with `sixel` or `ascii` read back as `auto`. Typed accessors are read in
`src/tui/screens/mixins/detail_focus.py`. `thumbnail_warning_dismissed` is set by the thumbnail warning dialog.

`resolved_browser()` names the browser whose cookies are used (`auto` = first detected, None for `none` or nothing found); the rule itself is `cookies.resolve_browser`. `rows_per_page` from old configs is ignored like any unknown key: a page is as many rows as fit. `local_show_hidden` is true only for a literal `true` (Local tab and its `/` search list dot entries; applies at the next Local load). `scroll_speed` is `slow` or `fast` only for those words and `normal` for anything else; `look` is `classic` only for that word and `modern` (the default) for anything else; `card_size` is `compact` only for that word and `comfortable` for anything else; `pageless` is true only for a literal `true` and concerns Classic (`tui/looks.py` combines the two). `prefer_av1` is true only for a literal `true`. `resume_playback_enabled` is on unless a literal `false`. `cookie_prewarm` (default true) is off only for a literal `false`.

`auto` picks the first detected browser. `none` reads no cookies. mpv is never given the browser.

## Known limits

- Tests that construct `Config` must pass `path=` to a tmp dir; the default path is the real user config.

`terminal` is the raw string (a name or a path), `auto` for anything else; `terminals.commands` decides whether it can be used.

Reviewed: 3c7d4439 only the card_size docstring changed; the accepted values are the same
