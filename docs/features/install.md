# Install, update, uninstall

> Verified: 2027-01-01 04:17 · Sources: `scripts/setup.sh`, `scripts/setup.ps1`, `src/bootstrap.py`, `src/linux_mpv.py`, `src/mac_mpv.py`, `src/release_download.py`, `src/updater.py`, `src/plat.py`, `src/deps.py`, `src/doctor.py`, `termtube`
> State: built
> Serves: `install`
> Owns: `src/bootstrap.py`, `src/linux_mpv.py`, `src/mac_mpv.py`, `src/release_download.py`, `src/updater.py`, `src/deps.py`, `src/doctor.py`, `src/plat.py`, `src/terminals.py`, `scripts/setup*.sh`, `scripts/setup.ps1`, `scripts/uninstall.*`, `scripts/launch-macos.sh`, `termtube`, `termtube.cmd`

## What it does

Installs TermTube on macOS, Linux and Windows with its own venv and managed Deno, ffmpeg and mpv; updates and removes it. The steps a person
follows are in [../guides/setup.md](../guides/setup.md).

## How it works

`scripts/setup.sh` or `scripts/setup.ps1` copies the code, builds the venv and runs `python -m src.bootstrap`, which downloads the tools into
`termtube-deps/bin`.

**mpv on macOS** is the official app, kept whole in `termtube-deps/bin/mpv.app` (`src/mac_mpv.py`); `bin/mpv` is a script that starts it.
Setup and `termtube --update` replace an older install that has only the binary.

**mpv on Linux** has no download. `src/linux_mpv.py` links an installed one: the distribution's `/usr/bin/mpv` first, then `PATH`,
taking the first that can decode video on the graphics card (NVDEC, VA-API or VDPAU; Homebrew's Linux mpv cannot). When none can, an
interactive `setup.sh`, or `python -m src.bootstrap` run by hand at a terminal, asks whether to run the package manager with `sudo`;
`termtube --update` and the in-app dependency check only print the command. Every later install repeats the warning. `termtube` / `termtube.cmd` find the venv and start `src/main.py`, which checks the
tools (`src/deps.py`). A desktop shortcut or macOS app opens TermTube through `src/terminals.py`, in the terminal the `terminal` setting names
([configuration.md](configuration.md)). Opened that way, the Local tab lists the home folder; from a command line it lists the terminal's current
folder, or `DIR`. `termtube --update` runs `src/updater.py`: tools, yt-dlp, app code. `termtube -w` (`--new-window`) opens the app in the terminal the shortcut would use and returns; it takes `DIR`, `--config` and `--debug` along. A second TermTube ends the first one's playback. `termtube --doctor` (`src/doctor.py`) reports versions, managed paths, config file, browser and terminal, and exits 1 when a required tool is missing or does not run. `src/plat.py` holds every per-OS path and call.

## Code

`src/terminals.py`, `src/bootstrap.py`, `src/linux_mpv.py`, `src/mac_mpv.py`, `src/release_download.py`, `src/updater.py`, `src/deps.py`, `src/doctor.py`, `src/plat.py`, `scripts/setup.sh`, `scripts/setup-shortcut.sh`,
`scripts/setup.ps1`, `scripts/uninstall.sh`, `scripts/uninstall.ps1`, `scripts/launch-macos.sh`, `termtube`, `termtube.cmd`.

## Rules that must hold

| Rule | Test |
|---|---|
| Only the managed bin folder satisfies the dependency check; system copies never do. | `test_is_tool_installed_looks_only_in_the_bundled_dir`, `test_system_copies_do_not_satisfy_the_check` |
| The installer never runs `sudo` without a yes at a terminal. | `test_sudo_runs_only_after_a_yes`, `test_an_update_never_asks_for_or_runs_sudo` |
| A `dev` install is never overwritten by the updater. | `test_nothing_is_downloaded_when_current_or_dev` |
| Nothing updates in the background. | none yet |
| `--new-window` opens the configured terminal with absolute paths and never starts the app in the caller's terminal. | `test_new_window_forwards_absolute_paths_and_returns` |
| `--doctor` asks only the managed tools, offers no install and writes nothing, and a broken config does not stop it. | `test_missing_managed_tool_exits_one_and_writes_no_config`, `test_broken_config_is_reported_without_crashing` |
| An interrupted download never replaces a working binary. | `test_an_interrupted_download_keeps_the_working_binary` |
| Uninstall keeps config, history, cache and downloads unless asked to purge; downloads are never removed. | `test_uninstall_keeps_config_history_cache_and_downloads`, `test_uninstall_purge_still_keeps_downloads` |

## Limits

- Downloads are not checksum or signature verified.
- Interactive installer prompts and the desktop shortcut are checked by hand only.

## How to check it

`src/tests/unit/test_bootstrap_install.py`, `src/tests/unit/test_bootstrap_linux_mpv.py`, `src/tests/unit/test_updater.py`, and the `real app`
pipeline jobs ([../guides/ci.md](../guides/ci.md)).
