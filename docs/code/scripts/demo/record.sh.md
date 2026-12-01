# scripts/demo/record.sh

Records the demo and makes every output from it: `vhs` plays the tapes in `scripts/demo/tapes/` against the stage, then
`ffmpeg` cuts the shell setup (`LEAD`) off the raw take and writes `website/public/demo/hero.mp4` (H.264) and `hero.webm` (VP9)
for the site and `assets/demo/hero.gif` (10 fps, 128-colour palette) for the README. Screenshots are written by the tapes.

- The GIF and videos come from one raw take so they always match. VHS's own GIF was larger and kept the setup line.
- A watchdog sends TERM after `LIMIT` seconds. Every step runs through `run` (in the background, then `wait`), because bash
  runs a trap only between commands: a hung foreground `vhs` would have held the TERM until it ended by itself.
- The exit trap kills the running step, any stage started under `.demo-build/` (the tapes pass `--workdir` there, so a stage
  the owner started by hand or an editor on `stage.py` never matches), and removes `.demo-build/`.
- The watchdog's output is sent nowhere: inherited, it kept a caller's pipe open after the script had finished.
- How to use it and what to check afterwards: [the demo guide](../../../guides/demo.md).
