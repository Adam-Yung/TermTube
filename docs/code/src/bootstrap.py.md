# src/bootstrap.py

Downloads and installs the three bundled tools (deno, ffmpeg, mpv) into `~/.local/termtube-deps/bin/` (`%LOCALAPPDATA%\termtube-deps\bin\` on Windows). Stdlib only, so `setup.sh` can run `python -m src.bootstrap` straight after creating the venv, before any pip package exists. Version and platform per tool are recorded in `termtube-deps/versions.json`. History: [docs/decisions/runtime-and-env.md](../../decisions/runtime-and-env.md).

## Invariants

- `is_tool_installed`, `get_deps_dir` and `get_deps_bin` live in `src/plat.py` (stdlib, cheap to import) and are imported here. `is_tool_installed` looks only in the managed bin dir; a system copy never counts, so versions stay under our control.
- `release_download.download` writes `<dest>.tmp` and `os.replace()`s it after a size check against `Content-Length`. An interrupted download never overwrites a working binary.
- This file decides what to install and where each binary goes; `src/release_download.py` fetches and explains failures.
- yt-dlp is not installed here. It is a pip package, updated by `src/updater.py`.

## Platform quirks

- **mpv on macOS** is an `.app` bundle inside `mpv.tar.gz`. The whole bundle is kept; how, and why `bin/mpv` is a script, is in `mac_mpv.py.md`. An install without `bin/mpv.app` counts as not installed, so setup replaces it.
- **mpv asset name** embeds the macOS major version (`macos-15-arm`). A release without that exact asset fails the download. When the GitHub API is rate-limited, `v0.39.0` is used.
- The mpv fallback tag `v0.39.0` has no macOS asset (404), which is how a rate-limited first CI run failed.
- **mpv on Linux** has no download. An installed `mpv` is **linked** into the managed bin dir (`bin/mpv` symlink; version recorded as `system`), because the dependency check and `player.mpv_exe` look only there. Which one, and when sudo may be asked for, is `src/linux_mpv.py` (`linux_mpv.py.md`).
- **ffmpeg on macOS** comes from `eugeneware/ffmpeg-static` (`.gz` binaries, fallback tag `b6.1.1`), then `evermeet.cx` if the download fails. Linux/Windows use BtbN builds. A `.tar.xz` needs the `lzma` module; a Python built without it prints a hint.
- Archives are extracted with `filter="data"` when the running Python supports it.

## Interface

- Callers: `src/deps.py` (`install_tool`), `src/updater.py` (`install_all(force=True)`), `scripts/setup.sh` and `setup.ps1` (`python -m src.bootstrap`; `--no-prompt` means never ask to install the distribution's mpv).
- Exit code of `python -m src.bootstrap` is 0 only if every tool installed. Setup continues on failure.

## Limits

- No checksum or signature verification of downloaded archives; trust rests on HTTPS and the upstream release.

Reviewed: d4d96019
