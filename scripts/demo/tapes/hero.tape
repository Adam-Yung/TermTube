Source scripts/demo/tapes/settings.tape
Output .demo-build/hero.mp4

Type@1ms 'termtube() { .venv/bin/python scripts/demo/stage.py --workdir "$PWD/.demo-build/stage-hero"; }; clear'
Enter
Sleep 400ms
Type "termtube"
Sleep 300ms
Enter
Sleep 4.5s

Right Sleep 700ms
Right Sleep 700ms
Down Sleep 1.2s
Screenshot assets/demo/home.png

Type "/" Sleep 600ms
Type "night walk" Sleep 500ms
Enter Sleep 2s
Right Sleep 1s
Screenshot assets/demo/search.png

Type "a" Sleep 3s
Type "]" Sleep 400ms
Type "]" Sleep 1.2s
Right Sleep 500ms
Type "e" Sleep 700ms
Right Sleep 500ms
Type "e" Sleep 900ms
Screenshot assets/demo/playing.png
Type "q" Sleep 2.2s
Screenshot assets/demo/queue.png
Escape Sleep 800ms

Type "c" Sleep 2.5s
Screenshot assets/demo/channel.png
Escape Sleep 1s

Type "L" Sleep 2s
Screenshot assets/demo/history.png
Type "L" Sleep 2.2s
Screenshot assets/demo/library.png
Sleep 1s
