# Todo

Open work only. Present state: [status.md](status.md). Plans: [plans/](plans/).

1. **Live checks by the owner**: [guides/morning-checklist.md](guides/morning-checklist.md) (signed-in browser, real terminal, Windows Terminal), and the Local tab's thumbnails, a large or network folder and Windows paths.
2. **Local tab follow-ups** (owner decides): lengths for rows never highlighted, a hidden-files toggle, recursive play.
3. **mpv-window keys in a playlist video run**: check in a real video window (tested only against a headless mpv).
4. **Branch protection** on `main` requiring the six pipeline jobs (owner, GitHub settings).
5. **Actions versions**: bump `actions/checkout` and `actions/setup-python` when newer majors exist (Node 20 deprecation).
6. **mpv lookup**: `player.mpv_exe` falls back to `PATH` (and mpv.net on Windows), against the bundled-binaries rule in `AGENTS.md`; the owner decides which is right.
7. **Windows installer** (found 2026-12-24, needs Windows to prove): `Bootstrap-Dependencies` in `scripts/setup.ps1` runs `-m src.bootstrap` from the
   caller's folder, the fault fixed in `setup.sh`; in `termtube.cmd`, `exit /b %ERRORLEVEL%` inside a block returns the code from before the uninstaller ran.
8. **Owner decides, code that may go** (de-slop, 2026-12-24):
   - `Cache.register_focus` and its counts: only tests call it, while `decisions/feeds-and-paging.md` and the glossary say three focuses hide a video. Delete, or wire it up again.
   - The `ssl_pref` file of `src/sponsorblock.py`: it cannot change which certificate context is used.
   - `SourceError.retry_after` and the handle forms of `channel_ref.parse`: only tests read them.
9. **Owner decides, behaviour**: one failed fetch ends paging on a channel page without a message (`channel_content.py`); an invalid `cache_ttl` value
   becomes one hour, not that key's default; a cached video file that is not UTF-8 raises instead of reading as missing.
