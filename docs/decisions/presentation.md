# Presentation

How TermTube is shown to people who have not installed it: README, recordings, website.

## 2026-11-30 — Fictional stage, VHS recordings, Astro on GitHub Pages

Decided with the owner for v1.0, to get more people to try it.

- **Fictional, hermetic content.** Every recording runs the real app on made-up channels and videos with drawn pixel-art
  thumbnails (`scripts/demo/`), never the owner's account. The owner did not want their Home feed public, and real search results
  would put other people's titles and thumbnails in our marketing. Rejected: recording the real app and blurring private parts
  (one missed frame leaks; not reproducible).
- **VHS records a real terminal.** The tapes drive the real app through ttyd, so what is shown is what users get. Rejected:
  Textual's SVG screenshots from a headless run (crisper, no install, but not a real terminal and no smooth video). VHS was
  installed with the owner's yes.
- **Half-block thumbnails on purpose.** VHS's terminal has no image protocol; the half-block art doubles as the "pixel" look the
  owner asked for.
- **Astro + Tailwind on GitHub Pages**, built by `.github/workflows/pages.yml`. Chosen by the owner over a plain static page.
  Replaces the earlier website plan (Astro on Vercel with one-click installers; deleted, git keeps it): Pages needs no
  account or domain, and the installers stay the scripts in `scripts/`.
- The site uses no web fonts, analytics or third-party scripts: the project promises no telemetry, and the page should too.
