# Showcase: README, demo recordings and website

> Verified: 2026-12-28 21:20 · Sources: `scripts/demo/stage.py`, `scripts/demo/catalog.py`, `scripts/demo/fakes.py`, `scripts/demo/pixelart.py`, `scripts/demo/record.sh`, `website/src/pages/index.astro`, `website/src/components/Install.astro`, `.github/workflows/pages.yml`
> State: built
> Serves: `showcase`
> Owns: `scripts/demo/*.py`, `scripts/demo/record.sh`, `website/astro.config.mjs`, `website/src/styles/global.css`

## What it does

Shows people what TermTube is before they install it: a README that opens with an animated demo, screenshots and a one-line
install; a website on GitHub Pages ([adam-yung.github.io/TermTube](https://adam-yung.github.io/TermTube/)); and the stage
that produces every picture in both.

## How it works

- **Stage** (`scripts/demo/stage.py`): the real app, started through `src.main`, on a private config and cache with a fictional
  YouTube (`catalog.py`, `fakes.py`) and pixel-art thumbnails (`pixelart.py`). Audio plays through the real mpv from silent local
  files. A socket guard refuses every host but this machine, and any proxy. No real account, feed, channel or video can appear. Comments are invented too.
- **Recording** (`scripts/demo/record.sh`): VHS drives the stage in a real terminal from the tapes in `scripts/demo/tapes/`, takes
  the stills, and ffmpeg turns one raw take into the README GIF and the site's WebM and MP4. Thumbnails are half-block art (the
  terminal VHS records has no image protocol), which is the pixel look the site leans on.
- **Website** (`website/`): one Astro page with Tailwind: hero video, feature rows with the stills, themes, key cheat sheet, install
  tabs with copy buttons, privacy. Stills are copied from `assets/demo/` at build time; the videos live in `website/public/demo/`.
  `.github/workflows/pages.yml` builds and publishes it on pushes to `main` that touch `website/` or `assets/demo/`.

How to rerecord and what to check: [../guides/demo.md](../guides/demo.md). Why it is built this way:
[../decisions/presentation.md](../decisions/presentation.md).

## Code

`scripts/demo/`, `website/`, `assets/demo/`, `.github/workflows/pages.yml`, `src/tests/unit/test_demo_stage.py`,
`src/tests/tui/test_demo_home.py`.

## Rules that must hold

| Rule | Test |
|---|---|
| Nothing real on screen: no account, feed, cookie or real video in any recording or still. New content goes in `catalog.py`. | `test_every_id_is_unique_and_never_a_real_youtube_id` |
| The stage never reaches the network; a function the app gains that reaches YouTube needs a fake in `fakes.py`. | `test_stage_guard_refuses_non_local_hosts`, `test_stage_guard_does_not_use_a_proxy` |
| The site's install commands are the README's. | `test_the_site_installs_the_way_the_readme_does` |

## Limits

- `b` (open in the browser) does nothing on the stage.
- The video window (`v`) is not recorded: mpv opens it outside the terminal.
- Real thumbnails (Kitty, Sixel) are not shown; VHS's terminal has neither protocol.
- The stage runs on macOS and Linux, not Windows.
