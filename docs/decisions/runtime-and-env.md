# Runtime and environment

Python environment, yt-dlp packaging, bundled dependencies, update strategy and setup scripts.

## 2026-04-25 — venv instead of conda/mamba

TermTube uses Python's built-in `venv` only. conda/mamba were removed. They need a separate toolchain (Miniforge/Anaconda) that most users lack, add solver complexity, and confuse environment activation. `venv` ships with Python 3.3+ and works the same everywhere. Portability wins over convenience.

## 2026-05-12 — Tool update strategy: GitHub nightly yt-dlp and Deno

TermTube manages its own tool update cadence. It uses no OS scheduler (no cron, launchd or Task Scheduler).

Why the GitHub nightly binary instead of apt/brew/winget for yt-dlp:
- Ubuntu apt stable ships yt-dlp about a year behind. It broke on the Nov 2025 JS runtime requirement.
- yt-dlp recommends the nightly channel for regular users.
- `yt-dlp --update-to nightly` reliably self-updates any GitHub-sourced binary.
- The `yt-dlp/yt-dlp-nightly-builds` build receives daily extractor fixes.

Why Deno is a required dependency:
- Since yt-dlp 2025.11.12, full YouTube support needs a JS runtime (`yt-dlp-ejs`).
- yt-dlp docs recommend Deno. It self-updates via `deno upgrade`.

`LAST_VERSION` update notifications:
- It stores the yt-dlp version string recorded after each successful update.
- On TUI launch, `check_for_update_notification()` runs `yt-dlp --version` in a background worker thread and compares. On a difference it shows a Textual `notify()` toast with old → new version.

`--update` CLI flag:
- It runs `run_all_updates(verbose=True)` synchronously, with no TUI and full stdout output.
- It forces the update regardless of `LAST_UPDATED` staleness.
- It exits 0 on full success and 1 on any failure.
- `main.py` handles it before `app.run()`, after logger setup.

The 2026-06-21 entry [yt-dlp as a Python library](#2026-06-21--yt-dlp-as-a-python-library-instead-of-a-standalone-binary) later replaced the standalone yt-dlp binary with a pip package.

## 2026-05-16 — setup.ps1 uses `Remove-PathSafe`, not `Remove-Item -Recurse -Force`

`Remove-Item -Recurse -Force` on a Windows directory junction follows the link and deletes the target's contents. In sync mode, `$AppDir` (`%LOCALAPPDATA%\TermTube`) is a junction to the user's source repo, so `Remove-Item -Recurse -Force $AppDir` would wipe the repo.

`Remove-PathSafe` checks the `ReparsePoint` attribute. For junctions and symlinks it calls `[System.IO.Directory]::Delete($Path, recursive=$false)`, which removes only the link. For real directories it does the standard recursive delete. Switching from sync to standard mode, or back, is safe.

## 2026-05-16 — setup.ps1 and setup.sh SHA256-hash requirements.txt

Pip's resolver dominates `setup_venv`, often 30–60 s even when nothing changes. Both scripts hash `requirements.txt` with SHA256 and store the digest at `<venv>/.requirements.sha256`. If the file is unchanged, the whole pip step is skipped. Any whitespace or version pin change invalidates the hash. No state lives in the user's home dir. Everything sits under `<venv>` and goes away with it.

## 2026-06 — Error-driven updates (redesign of the update strategy)

This redesign changed the 2026-05-12 [update strategy](#2026-05-12--tool-update-strategy-github-nightly-yt-dlp-and-deno).

- The sentinel file system (UPDATING, LAST_UPDATED, LAST_ATTEMPT) is removed.
- There are no background updates, no timers and no on-exit hooks.
- Updates trigger only when something is broken:
  - Empty feed: prompt a cookie refresh first, then a yt-dlp update if the feed is still empty.
  - Extraction errors, pattern-matched in the exception handler: prompt a yt-dlp update.
- `update_ytdlp()` runs `yt-dlp --update-to nightly` and records the new version.
- `termtube --update` stays for manual full tool updates.

## 2026-06-21 — yt-dlp as a Python library instead of a standalone binary

The bundled `yt-dlp_macos` was a PyInstaller "onefile" binary. On every call it extracted about 35 MB of Python and dependencies into `/tmp/_MEIxxxxxx`. macOS XProtect scanned those fresh files each time (the temp dir changes), adding 10–15 s per call. It was the largest bottleneck in the app: every feed fetch, search, URL resolution and download paid it.

Solution: install `yt-dlp` and `yt-dlp-ejs` as pip packages in the app's venv and use `yt_dlp.YoutubeDL` directly, with no subprocess. This:
- removes the extraction penalty (0 ms instead of 10–15 s);
- removes platform-specific subprocess code (Unix `select()` pipe reader, Windows threaded reader, `CREATE_NO_WINDOW` flags, binary name branching);
- gives one code path across macOS, Linux and Windows;
- allows explicit Deno discovery via `js_runtimes: {'deno': {'path': ...}}` instead of a PATH search.

Dependencies:
- `yt-dlp` (pip): core library.
- `yt-dlp-ejs` (pip): YouTube JS challenge solver scripts. The standalone binary bundled them. The pip package does not.
- `deno` (binary, `bootstrap.py`): JS runtime that runs the yt-dlp-ejs challenges.
- `ffmpeg` (binary, `bootstrap.py`): format merging for downloads. yt-dlp calls it internally.

Thread safety: `YoutubeDL` is not thread-safe. Each concurrent operation creates its own instance, as each worker thread used to spawn its own subprocess.

## 2026-11-15 — Keep `yt_dlp` off the main thread; keep-alive InnerTube transport

`main.py` imported `src.ytdlp` on the main thread only to call `cancel_all` at exit, adding about 170 ms before the UI started (319 to 347 ms against 134 to 157 ms for app import alone). It now consults `sys.modules`. The planned lazy imports inside `ytdlp.py`, `streams.py` and `downloads.py` were skipped: the warmup worker already imports them off the main thread, so they would add edits at many `yt_dlp.` sites for no first-paint gain. `innertube._post_json` moved from `urllib.request.urlopen` to a per-thread `http.client.HTTPSConnection` with a single retry for a stale reused connection; certificate verification is unchanged.

## 2026-11-15 — Row `TypedDict`s, annotations only

Rows stay plain dicts (they come from JSON, yt-dlp and the disk cache, and are mutated with `setdefault` all over). `src/entries.py` names their shapes for readers and editors and a fixture test keeps the parsers inside the declared keys. A runtime schema or dataclass was rejected: it would cost conversions at every boundary for no behaviour the UI needs.

## 2026-11-15 — `ruff` gates commits; not installed by the agent

`ruff.toml` (line length 120, rules `E,F,I,UP`) and a `ruff check .` step in `scripts/verify.sh`; `ruff>=0.8` in `requirements-dev.txt`. The owner approved installing it, but PyPI could not be reached from this network (connection reset), so its safety status could not be read and the hard rule in `AGENTS.md` (fail closed) applied: no `pip install` was run. The gate uses `.venv/bin/ruff`, else the `ruff` already on `PATH` (0.8.1, installed outside this repo). Linting found one real bug from the earlier refactor (an import removed from `watch_modal.py` that `_stop` still used), and the first run also sorted imports and removed unused ones across the tree.

## 2026-11-16 — Dev and app environments kept apart by a script

The installed app is a copy in `~/.local/share/TermTube` with its own venv; the checkout has `.venv`. They were never symlinked, but the checkout's venv was a copy of the app's (its `pyvenv.cfg` records the app path), and a bare `pip` in the owner's shell resolved to the app venv, so `ruff` was installed there. `scripts/dev-setup.sh` now checks the separation and installs only through `.venv/bin/python -m pip`; `scripts/verify.sh` refuses to run against a venv that is not the checkout's. Rejected: making `./termtube` use the app venv or the reverse (they must stay independent so a dev change cannot break the installed app).

## 2026-11-16 — Linux mpv is linked into the managed dir

The bundled-only dependency check (2026-11-15) meant a Linux user with a perfectly good `apt install mpv` still failed it on every launch, because `bootstrap` accepted a system mpv without putting anything in the managed bin dir. The mocked tests and a full suite run on a second Linux machine did not notice; designing a pipeline that runs the real app did. `bootstrap` now symlinks the distro's mpv into `~/.local/termtube-deps/bin/`. Rejected: letting `is_tool_installed("mpv")` fall back to `PATH` on Linux (two places would then decide what "installed" means). Also added: `TERMTUBE_CACHE_DIR`, so a Windows end-to-end run can isolate the cache without moving the bundled tools.

## 2026-11-16 — A three-layer pipeline instead of a bigger test suite

The owner wanted a green GitHub run to mean "TermTube works on this platform". More mocked tests cannot say that, so the pipeline has a gate (the existing suite on three operating systems), a real-install layer (the real installer, launcher and mpv over IPC) and a real-app layer (`scripts/e2e-local.py`: the installed app in a pty or ConPTY, real keys, real mpv, hermetic, no YouTube). YouTube is checked by a separate weekly canary (`canary.yml`) that is not a gate, because a service we do not control must not turn the build red for reasons no commit caused. Rejected: running search and playback against live YouTube in the gate (datacenter addresses are blocked unpredictably; a red build must mean a commit broke something); a pexpect/pyte screen model (Textual redraws only changed cells, so the harness asserts "text appeared after the key" plus mpv's own state over IPC instead of reading a screen).

## 2026-11-17 — Temp and IPC directories are verified, not just created

`os.makedirs(mode=0o700, exist_ok=True)` accepted any existing directory, including one another local user had created first at the predictable `/tmp/termtube-<uid>` or `<tmp>/TermTube`, or a symlink into somewhere else. `plat.private_dir` now creates 0700 and refuses a symlink, a non-directory or a foreign owner (fail closed); a loose mode on a directory we own is tightened. Used for the mpv socket directory and the debug log directory. The unlikely collision on a shared `/tmp` now stops the app at start rather than binding a socket in someone else's directory.

## 2026-11-17 — Download templates are confined to the download directory

`video_format` and `audio_format` were joined to the download directory without a check, so `../../x/%(title)s` or an absolute template wrote anywhere the user could. `downloads._outtmpl` now rejects those templates up front. A static check is not enough: yt-dlp keeps a field value of `..` as a path component (`prepare_filename` on a title of `..` gave `<dir>/../...mp4`), so `_StayInside`, a postprocessor at stage `video`, also resolves the computed filename and refuses one outside the directory before anything is written.

## 2026-11-29 — No way to tie the installed app to a checkout

Owner decision: what is installed does not depend on a repository. `setup.sh --refresh` (copy a checkout's code into the installed app) is
removed; the older `--sync` link mode was already gone. The install changes through `termtube --update` or a full setup run; development runs
from the checkout with its own venv. The junction and symlink guards in the uninstall and setup scripts stay: an old linked install may still
exist, and removing it must not delete the repository behind it.

## 2026-11-29 — One Python launcher picks the terminal; the shortcuts stay thin

The `terminal` setting applies to the desktop shortcut or app on all three systems: each runs `src/terminals.py`, which reads the
config and spawns the terminal. Rejected: shell and PowerShell reading `config.yaml` themselves (the terminal list three times, untestable,
broken by quoted YAML), and the app rewriting the shortcut files on a change (a stale shortcut fails silently). `auto` prefers terminals that
draw images, so on Linux an installed kitty, WezTerm, Ghostty or foot wins over the desktop's default terminal. Terminal.app stays with
`launch-macos.sh`, which owns its shell workarounds. A shortcut made before this change keeps its old behaviour until setup is run again;
the macOS bundle picks the change up from `--update`, because it only calls the script.

## 2026-11-29 — Linux mpv: the distribution's package, checked for hardware decoders

The installer linked whatever `mpv` came first on `PATH`; on the owner's machine that was Homebrew's, which has no NVDEC, VA-API or VDPAU, so video ran on a 4-core CPU beside an idle GeForce. Now `/usr/bin/mpv` comes first, a build must list one of those decoders, and an interactive install asks before running the package manager.

Rejected: **building from source** (asked for by the owner as the first choice): it still needs sudo for about 30 development packages and a compiler, takes 10 to 30 minutes or more on this CPU, breaks as upstream moves, and decodes through the same system FFmpeg and drivers as the distribution's build, so it gains nothing. **Flathub** `io.mpv.Mpv`: recent, but the sandbox needs holes for the IPC socket, temporary files and local media, and every launch is slower. **An unofficial AppImage**: third-party, hard to verify, and AppImages are known to fail at loading the host's video driver libraries. The distribution's mpv is older (0.37 on Ubuntu 24.04), which TermTube's flags allow.

## 2026-11-30 — The clipboard program gets no output pipes

`clipboard_copy` ran `xclip` with captured output. `xclip` leaves a child holding the selection and the pipes, so the call, made on the UI thread, did not return until something else took the clipboard; it also hung the test suite on a Linux desktop (the pipeline has no display, so it never showed there). Output now goes to `DEVNULL`, with a 5 s limit. Tests no longer reach any real clipboard program.

## 2026-11-30 — macOS mpv: keep the whole app bundle

The installer copied only `mpv` and its `lib/` out of `mpv.app`, dropping MoltenVK and the Vulkan driver manifest. mpv's native renderer then failed on every launch and it fell back to the deprecated `cocoa-cb`, where the video sometimes played with no window (`mpv_render_context_render() not being called or stuck`): 8 of 43 launches of local clips, against 0 of 33 with the whole bundle. `bin/mpv` is now a shell script that execs the binary inside `bin/mpv.app`; through a symlink mpv does not find its bundle. The bundle's `mpv.conf` is deleted: it sets `pseudo-gui` and logs every play to `~/Library/Logs/mpv.log`, against incognito. Editing the bundle breaks its ad-hoc seal, which did not stop it running. Rejected: forcing options on the old layout (macOS has no other working renderer without MoltenVK).

## 2026-11-30 — Tool settings in `pyproject.toml`

`pytest.ini` and `ruff.toml` became the `[tool.pytest.ini_options]` and `[tool.ruff]` tables of one `pyproject.toml`, to keep the
repository root short. It holds tool settings only; TermTube is still installed by the setup scripts, not as a package.
The other root files stay where they are on purpose:

- `README.md`, `LICENSE`, `AGENTS.md`, `CLAUDE.md`: GitHub and the agent tools look for them at the root.
- `VERSION`, `requirements.txt`, `termtube`, `termtube.cmd`: part of the installed app's layout. Installs from v0.6 to v1.0 update
  by swapping only `src/` and `scripts/` and read `requirements.txt` and `VERSION` at the release root, and their `termtube`
  command is a link to the launcher at the root, so moving any of them would break `termtube --update` for existing users.
- `requirements-dev.txt`: where Python developers expect it; `scripts/dev-setup.sh` and the pipeline read it.

## 2026-12-24 — The Windows installer works from any folder

**Decided (owner):** fix it and prove it on GitHub's Windows runners.

- `setup.ps1` ran `-m src.bootstrap` from the caller's folder. It worked from the checkout, which has a `src` of its own, and installed no tools from
  anywhere else, with a warning only. It now runs from the installed copy, and always after the files and the venv are in place; it used to run first
  when an older install existed.
- `termtube --uninstall` returned the exit code from before the uninstaller ran, and cmd reported a missing batch file, because the uninstaller
  deletes the launcher that started it. The launcher now ends its own script before it hands over.
- The pipeline starts both installers from another folder, and on Windows uninstalls at the end.

## 2027-01-01 — Command line: flags that Settings covers are gone; `DIR`, `--new-window`, `--doctor`

**Decided (owner):** remove options the Settings page covers, add a directory argument, a new-window option and a doctor command.

- Removed `--clear-cache`, `--clear-history`, `--browser-help` (Settings does each) and `--test` (developers have `scripts/verify.sh`). `--level` became
  `--debug [LEVEL]`, so a `DIR` cannot follow a bare `--debug`.
- `--new-window` reuses `src/terminals.py`. Its arguments cross as one hex word: iTerm, Terminal.app's shell, tmux, `wt` and `cmd` each re-parse a command
  line their own way, and quoting for all of them is not testable here.
- Not built: `termtube URL` and a start-on-Search option.

## 2027-01-01: a shortcut starts in the home folder
Owner request: the app launcher and desktop shortcut start TermTube in the home folder; the command line keeps the current folder. The
change is in `src/terminals.py` and `scripts/launch-macos.sh`, which installed shortcuts already call, so none has to be recreated.
The app still opens on Home. Rejected: setting the folder in each shortcut file, which existing installs would not get.
