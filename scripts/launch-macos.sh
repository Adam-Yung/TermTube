#!/bin/bash
# Opens a terminal window and runs TermTube in it (the one in Settings, else Terminal.app), whatever the user's shell startup files do.
# Usage: launch-macos.sh /path/to/termtube [packed-args]   (packed-args: one shell-safe word from src/terminals.py)
#
# Terminal.app always starts the user's login shell, so rc files run first and may block (tmux
# auto-attach), print prompts or start other multiplexers. Typing the command blindly can land in the
# wrong place. So: open an empty window, watch what runs on its tty, and then
#   - plain idle shell        -> type `exec termtube` into it
#   - tmux took over          -> detach that client so the rc falls through to a plain prompt, then as above
#                               (if the rc exec'd tmux and the window closes, run in a new tmux window instead)
#   - anything else / timeout -> type the command anyway (best effort)
# TERMTUBE_LAUNCH_NOOPEN=1 skips opening a window (tests): the tty is then read from TERMTUBE_LAUNCH_TTY.

set -u
BIN="${1:?usage: launch-macos.sh /path/to/termtube}"
# Without a command line this is the app: a login shell or tmux may have left the user's home folder.
if [[ -n "${2:-}" ]]; then RUN="exec '$BIN' $2"; else RUN="cd && exec '$BIN'"; fi
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:$PATH"
TIMEOUT_TICKS="${TERMTUBE_LAUNCH_TICKS:-60}"   # x0.5 s

# src/terminals.py opens the terminal the `terminal` setting names. It exits non-zero when Terminal.app is the one
# to use (or nothing could start): the rest of this script drives that. TERMTUBE_TERMINAL=terminal forces it.
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ "${TERMTUBE_LAUNCH_NOOPEN:-}" != 1 && "${TERMTUBE_TERMINAL:-}" != terminal ]]; then
    "$APP_DIR/.venv/bin/python3" "$APP_DIR/src/terminals.py" "$BIN" && exit 0
fi

if [[ "${TERMTUBE_LAUNCH_NOOPEN:-}" == 1 ]]; then
    tty="${TERMTUBE_LAUNCH_TTY:?}"
else
    tty=$(/usr/bin/osascript <<'OSA'
tell application "Terminal"
    activate
    set t to do script ""
    return tty of t
end tell
OSA
    ) || exit 1
fi
short="${tty#/dev/}"

# Processes on the window's tty, minus the `login` wrapper. Prints "<stat> <command>" lines.
tty_procs() {
    ps -t "$short" -o stat=,comm= 2>/dev/null | awk '{ n=$2; sub(".*/","",n); sub("^-","",n); if (n!="login") print $1, n }'
}

type_command() {
    /usr/bin/osascript - "$tty" "$RUN" <<'OSA'
on run argv
    tell application "Terminal"
        repeat with w in windows
            repeat with t in tabs of w
                if (tty of t) is (item 1 of argv) then
                    do script (item 2 of argv) in t
                    return
                end if
            end repeat
        end repeat
    end tell
end run
OSA
}

tmux_session_for_tty() {
    tmux list-clients -F '#{client_tty} #{session_name}' 2>/dev/null | awk -v t="$tty" '$1==t { print $2; exit }'
}

stable=0
last_session=
for ((i = 0; i < TIMEOUT_TICKS; i++)); do
    sleep 0.5
    procs=$(tty_procs)
    if grep -q ' tmux$' <<<"$procs"; then
        session=$(tmux_session_for_tty)
        if [[ -n "$session" ]]; then
            # The user's rc auto-attached tmux. Detach this window's client: an rc that merely runs
            # `tmux new-session` carries on to a plain prompt, where TermTube then runs outside tmux.
            last_session="$session"
            tmux detach-client -t "$tty" 2>/dev/null
            stable=0
        fi
        continue
    fi
    # An rc that `exec`s tmux ends the shell on detach: the window is gone, so use the session instead.
    if [[ -n "$last_session" && -z "$procs" ]]; then
        exec tmux new-window -t "$last_session:" -n TermTube "$RUN"
    fi
    # One process left on the tty that is not a multiplexer: the shell has finished its startup files.
    if [[ $(grep -c . <<<"$procs") -eq 1 ]]; then
        stable=$((stable + 1))
        if ((stable >= 3)); then
            type_command
            exit 0
        fi
    else
        stable=0
    fi
done

type_command
