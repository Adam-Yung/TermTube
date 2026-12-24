# termtube.cmd

Windows launcher, equivalent of [termtube](termtube.md). Same four-step lookup: `.venv\Scripts\python.exe` beside the script, then `%LOCALAPPDATA%\Programs\TermTube`, then run `scripts\setup.ps1 -NoPrompt`, then fail.

- Sets `PYTHONUTF8=1` and `PYTHONIOENCODING=utf-8`. Without them, Windows consoles on cp1252 crash on the TUI's non-ASCII output.
- `--uninstall` runs `scripts\uninstall.ps1` from the checkout or the install dir before looking for Python, and returns the uninstaller's exit code. The uninstaller deletes this file, after which cmd cannot read on: even an `exit /b` that it has already read fails with "The batch file cannot be found" and code 1. So `(goto)`, without a label, ends the script first; the rest of that line still runs (`test_windows_scripts.py`).
- `setup.ps1` puts the install dir on the user `PATH`, which is how `termtube` resolves to this file.
- CRLF line endings are required for `goto` labels in batch files; keep them.
