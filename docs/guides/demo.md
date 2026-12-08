# Rerecord the demo

> Verified: 2026-12-08 10:00 · Sources: `scripts/demo/record.sh`, `scripts/demo/stage.py`, `scripts/demo/tapes/hero.tape`, `scripts/demo/tapes/themes.tape`, `website/package.json`

The README GIF, the stills and the website's videos all come from one script. Rerecord after a UI change that shows in them.
What the pieces are: [../features/showcase.md](../features/showcase.md).

## Once

```bash
brew install vhs          # also installs ttyd; ffmpeg is needed too
scripts/dev-setup.sh --install
(cd website && npm ci --ignore-scripts)
```

## Each time

```bash
scripts/demo/record.sh                 # about two minutes; writes assets/demo/ and website/public/demo/
(cd website && npm run dev)            # look at the site with the new recordings: http://localhost:4321/TermTube/
```

Try the stage by hand: `.venv/bin/python scripts/demo/stage.py` (`--theme ocean`, `--workdir DIR` to keep its files).

## Check before committing

- Open every PNG in `assets/demo/` and play `website/public/demo/hero.mp4`: only fictional channels, no paths from your machine,
  no real account. The Local tab must not be in a recording (it lists a folder of the machine running it).
- `assets/demo/hero.gif` stays under about 3 MB so the README loads quickly on GitHub.
- Changing the steps: edit `scripts/demo/tapes/hero.tape`; screenshots are named there. Read
  [its notes](../code/scripts/demo/tapes/hero.tape.md) first: three VHS settings break the recording.

## Publishing the site

`.github/workflows/pages.yml` publishes on a push to `main` that touches `website/` or `assets/demo/`. The repository needs
Settings → Pages → Source: **GitHub Actions** once.
