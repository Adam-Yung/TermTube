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

## Shortcuts start in the home folder

`main` (the shortcuts' entry) forwards `--cwd <home>`, so the Local tab lists the home folder. Without it the folder is the shortcut's: the install
folder on Windows, whatever the launcher or desktop picks elsewhere. It is `--cwd`, not `DIR`, so the app still opens on Home.
`open_window` is not affected: it carries the caller's own folder.

## New window from the command line

`open_window` uses the same list as the shortcuts, with two differences: it reads `terminal` from the given config file, and
it runs [launch-macos.sh](../scripts/launch-macos.sh.md) itself for Terminal.app, with `TERMTUBE_TERMINAL=terminal` so the script does
not choose again from the default config.

- The arguments cross as one hex word, `--window-args-<hex of JSON>`, which `unpack_args` decodes. They would otherwise be re-parsed by
  iTerm's command string, the shell Terminal.app types into, tmux, `wt` (`;` splits commands) or `cmd` (`%` cannot be escaped on a command
  line). The launcher path stays the only quoted word, which `cmd /k` needs to keep its quotes.
- `TMUX` and `TMUX_PANE` are dropped, or a window opened from inside tmux would think it is in tmux.
- The 2 s start check applies, so the call returns after about 2 s, not when TermTube exits.

## Custom paths

A path whose name matches a known terminal gets that terminal's flags. Any other gets `-e <command>`, the xterm convention; on macOS
an `.app` is opened with `open -n -a`. A terminal with another flag takes a `{cmd}` token (`/usr/bin/foo --run {cmd}`); then the
value is split like a shell line, so a path with spaces needs quotes. `{cmd}` becomes one word per part of the command: the launcher,
then the packed arguments if any.

## Limits

- Only the kitty recipe on macOS has been run in a real desktop. The others follow each terminal's documented flags.
- `open_window` has run on macOS with kitty only: not iTerm, Terminal.app, Linux or Windows. A Linux terminal whose `-e` takes only one word would fail with arguments.
- A launcher path with `&`, `^`, parentheses (Windows `cmd`), `;` (`wt`) or `'` (Terminal.app) is not handled.
- Detection looks at `PATH` (Linux, Windows) or the Applications folders (macOS). A terminal elsewhere needs its path.

Windows has no executable bit, so there a custom path must end in `.exe`, `.cmd`, `.bat` or `.com`.
