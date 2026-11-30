# src/linux_mpv.py

Chooses the mpv that `src/bootstrap.py` links into the managed bin dir on Linux, where there is no download. Stdlib only, for the same reason as `bootstrap`. Decision: [docs/decisions/runtime-and-env.md](../../decisions/runtime-and-env.md).

## Which mpv

- Candidates, in order: `/usr/bin/mpv` (the distribution's, signed and built with the system's drivers), then the first `mpv` on `PATH`. The distribution comes first because `PATH` often leads to a Homebrew build, whose Linux mpv has no NVDEC, VA-API or VDPAU and left video on the processor.
- A candidate qualifies if `--hwdec=help` lists `nvdec`, `vaapi` or `vdpau`. That lists what the build contains, so it works without a display; it does not prove that the driver and graphics card work. `watch_decoding` reports that at play time.
- With none qualifying, the first candidate is still linked (video plays on the processor) and the command to install a better one is printed, on that run and on every later install that keeps the link (`warn_if_software`).
- A symlink that PATH resolves back into the managed dir is not a candidate. A real file already at `bin/mpv` was put there by the user and is left alone.
- `needs_relink` lets an install without `--force` replace a link that lacks decoders once a build with them exists. It never replaces a working link with another one that also lacks them.

## sudo

`offer_distro_mpv` is the only caller of the package manager. It asks first, defaults to no, and does nothing unless stdin and stdout are a terminal. `bootstrap` calls it only for `python -m src.bootstrap` without `--no-prompt` (what an interactive `setup.sh` runs, or a person by hand), never from `--update` or the in-app dependency check, which only print the command.
