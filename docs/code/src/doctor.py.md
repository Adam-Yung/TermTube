# src/doctor.py

`termtube --doctor`: the report a user pastes when an install misbehaves. `main` calls `run` before the dependency check.

## Invariants

- No network, no install offer, no cookie read, no write. It builds `Config` with `create=False`, and `resolved_browser` only looks for installed browsers.
- Only managed tool paths are run, as `AGENTS.md` requires; a copy on `PATH` never counts.
- `src.config` is imported inside the guarded block: a missing yaml library or a hand-edited file with a wrong type is reported, not raised.
- A broken config does not change the exit code; only a tool or yt-dlp that is missing or does not run does.
