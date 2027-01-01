# scripts/launch-macos.sh

Opens a terminal window and runs TermTube in it. Called by the `TermTube.app` launcher that [setup.sh](setup.sh.md) writes; argument is the absolute path of the `termtube` launcher. An optional second argument is the packed command line that
[`open_window`](../src/terminals.py.md) forwards: one word of letters, digits and `-`, appended unquoted to the typed command.

## The chosen terminal first

[src/terminals.py](../src/terminals.py.md), run with the venv's Python, opens the terminal the `terminal` setting names (default `auto`: kitty, WezTerm, Ghostty, iTerm2, Alacritty, in that order). It exits non-zero when Terminal.app is the one to use, or nothing started, and the script goes on to drive Terminal.app itself; a missing venv ends up there too. `TERMTUBE_TERMINAL=terminal` forces Terminal.app.

Terminal.app is last because it has no image protocol (no Kitty graphics, Sixel or iTerm2 images), so thumbnails fall back to block-character pixel art, and it always goes through the user's login shell. The others support images and run a command directly, so none of the workarounds below apply to them.

## Terminal.app: why it does not just type the command

Terminal.app always starts the user's login shell, so their rc files run first, and we cannot know what they do. A `.zshrc` that runs `tmux new-session -A -s main` blocks there, and TermTube must not end up inside tmux. `.terminal` profiles with `RunCommandAsShell` off were tried and still go through the login shell, so there is no way to skip the rc files on Terminal.app.

## Behaviour

1. Opens an empty window (`do script ""`) and reads its tty.
2. Polls `ps -t <tty>` every 0.5 s (minus the `login` wrapper):
   - a `tmux` client on the tty (the user's rc auto-attached): finds it with `tmux list-clients` and runs `tmux detach-client` on it, so an rc that just runs `tmux new-session` falls through to a plain prompt and TermTube runs outside tmux. If the rc `exec`ed tmux, the window dies on detach and it falls back to `tmux new-window` in that session;
   - exactly one process for three polls in a row (the shell is idle at its prompt): types `exec '<termtube>'` with the packed arguments into that tab, or
     `cd && exec '<termtube>'` when there are none (the app was opened), so TermTube starts in the home folder whatever the rc files did;
   - 30 s timeout: types the command anyway.
3. `exec` makes the window close when TermTube exits cleanly.

## Limits

- Other multiplexers (screen, zellij) are not special-cased; the typed command goes into them.
- A shell whose startup runs a child process the whole time delays the typing until the timeout.
- Tested by hand with the plain shell and with a tmux auto-attach (fake `termtube`); no automated test, because it opens real Terminal windows. `TERMTUBE_LAUNCH_NOOPEN=1` plus `TERMTUBE_LAUNCH_TTY` lets a test point it at an existing tty.

Reviewed: 246af469
