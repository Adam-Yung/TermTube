# src/terminals.py

Picks the terminal the desktop shortcut or macOS app opens TermTube in, from the `terminal` setting. The shortcuts run it by path
(`python src/terminals.py <termtube launcher>`), hence the `sys.path` line; the Settings screen imports `detect_installed` and
`custom_command`. Decision: [runtime-and-env.md](../../decisions/runtime-and-env.md).

## Rules

- `commands` never leaves the user without a window: the chosen terminal goes first and every installed one follows, so an
  uninstalled or mistyped choice falls back to `auto`.
- Order is priority. Terminals that draw images lead. On Linux the desktop's own default (`xdg-terminal-exec`, then
  `x-terminal-emulator`) comes next. The list must cover each desktop's stock terminal: the `.desktop` entry has `Terminal=false`, so
  an unlisted one means no window unless the setting holds its path.
- Windows uses `wezterm-gui`; `wezterm.exe` is a console program and would leave an extra window.
- `None` in the list means Terminal.app. [launch-macos.sh](../scripts/launch-macos.sh.md) owns driving it (login shell, tmux), so
  `main` exits 1 there and the script carries on.
- A terminal counts as started when it exits 0 or is still running after 2 s; otherwise the next one is tried.
- A broken `config.yaml` reads as `auto`: the app itself reports the parse error once it runs.
- Messages go to stderr, which a shortcut discards (`pythonw` has none). Settings refuses a bad path up front.

## Custom paths

A path whose name matches a known terminal gets that terminal's flags. Any other gets `-e <command>`, the xterm convention; on macOS
an `.app` is opened with `open -n -a`. A terminal with another flag takes a `{cmd}` token (`/usr/bin/foo --run {cmd}`); then the
value is split like a shell line, so a path with spaces needs quotes.

## Limits

- Only the kitty recipe on macOS has been run in a real desktop. The others follow each terminal's documented flags.
- Detection looks at `PATH` (Linux, Windows) or the Applications folders (macOS). A terminal elsewhere needs its path.

Windows has no executable bit, so there a custom path must end in `.exe`, `.cmd`, `.bat` or `.com`.
