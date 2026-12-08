Source scripts/demo/tapes/settings.tape
Output .demo-build/themes.mp4

Type@1ms '.venv/bin/python scripts/demo/stage.py --theme amber --workdir "$PWD/.demo-build/stage-amber"'
Enter
Sleep 5s
Down Sleep 300ms
Down Sleep 1.5s
Screenshot assets/demo/theme-amber.png
Ctrl+C
Sleep 2s

Type@1ms '.venv/bin/python scripts/demo/stage.py --theme ocean --workdir "$PWD/.demo-build/stage-ocean"'
Enter
Sleep 5s
Down Sleep 300ms
Down Sleep 1.5s
Screenshot assets/demo/theme-ocean.png
Ctrl+C
Sleep 2s

Type@1ms '.venv/bin/python scripts/demo/stage.py --theme midnight --workdir "$PWD/.demo-build/stage-midnight"'
Enter
Sleep 5s
Down Sleep 300ms
Down Sleep 1.5s
Screenshot assets/demo/theme-midnight.png
Ctrl+C
Sleep 2s

