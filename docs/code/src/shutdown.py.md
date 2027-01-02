# src/shutdown.py

Ends the app when something outside asks: SIGHUP, SIGTERM, or a terminal that has gone away. `main` creates one `ExitRequest`, registers `on_signal`, and `TermTubeApp.on_mount` hands it the running loop with `attach`. Why: `docs/decisions/concurrency.md` (2026-11-28).

## The failure it prevents

When the terminal is gone, Textual's input thread reads end-of-file in a loop at 100% CPU until its exit event is set, which only a normal app shutdown does. The thread is not a daemon, so an interpreter that leaves any other way waits for it forever. A signal handler that calls `sys.exit` can interrupt Textual's own shutdown, and a shell forwarding the hangup sends a second one that does exactly that.

## `ExitRequest.request(code)`

- Only the first call acts.
- With a running loop: starts the backstop timer (`GRACE_S`), then queues the app's normal quit with `call_soon_threadsafe` (safe from a signal handler and from the watch thread, and it wakes the loop).
- Before the app runs: `cleanup` and `sys.exit(code)`.
- The timer runs `cleanup` and `os._exit(code)`. It is a thread, so a stuck event loop or a blocked write to the dead terminal does not stop it.

`code` is also what `main` exits with after `app.run()` returns. A dead terminal can turn it into 120 (Python failing to flush stdout).

## Watching the terminal

A daemon thread checks stdin every `WATCH_S` with `poll`: `POLLHUP` means the terminal is gone, signal or not. Not on Windows (no `select.poll`, no SIGHUP) and not when stdin is not a terminal.

## Tests

`src/tests/unit/test_shutdown.py` runs a minimal Textual app with these handlers on a real pseudo-terminal.

Reviewed: 07d39362 Runtime values moved to src/tuning.py. The defaults and calling sequence are unchanged.
