#!/usr/bin/env bash
# Record the demo with VHS on the fictional stage, then make the README GIF and the site's videos from the raw take.
# Needs vhs (brew install vhs) and ffmpeg. Writes assets/demo/ and website/public/demo/.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."

readonly BUILD=.demo-build SITE=website/public/demo STILLS=assets/demo
readonly LEAD=0.9      # seconds of shell setup at the start of each take, cut from every output
readonly LIMIT=600     # seconds for the whole run before it is stopped

for tool in vhs ffmpeg; do
    command -v "$tool" >/dev/null || { echo "$tool not found: brew install $tool" >&2; exit 1; }
done

cleanup() {
    set +e  # every step below runs even when one finds nothing to stop
    [[ -n ${step:-} ]] && kill "$step" 2>/dev/null
    if [[ -n ${watchdog:-} ]]; then
        pkill -P "$watchdog" 2>/dev/null
        kill "$watchdog" 2>/dev/null
    fi
    # A take cut short leaves its stage and mpv behind; only stages started in this build folder match.
    pkill -f "$PWD/$BUILD/stage" 2>/dev/null
    rm -rf "$BUILD"
    return 0
}
trap cleanup EXIT
trap 'exit 130' INT TERM
# Silent on purpose: an inherited stdout would hold a caller's pipe open after the script ends.
{ sleep "$LIMIT"; kill -TERM $$; } >/dev/null 2>&1 &
watchdog=$!

# Each step runs in the background and is waited for: bash runs a trap only between commands, so a hung
# foreground vhs would keep the watchdog's TERM from stopping it.
run() {
    "$@" &
    step=$!
    wait "$step"
}

# VHS 0.12 sometimes loses its terminal mid-take ("use of closed network connection"); a fresh take usually passes.
record() {
    local attempt
    for attempt in 1 2 3; do
        run vhs "$1" && return 0
        echo "record.sh: $1 failed (attempt $attempt), retrying" >&2
        pkill -f "$PWD/$BUILD/stage" || true
        rm -rf "$BUILD"/stage-*  # a stage seeds its folder from scratch: playlists would double up
    done
    return 1
}

rm -rf "$BUILD" && mkdir -p "$BUILD" "$SITE" "$STILLS"
record scripts/demo/tapes/hero.tape
record scripts/demo/tapes/themes.tape

run ffmpeg -loglevel error -y -ss "$LEAD" -i "$BUILD/hero.mp4" -an -c:v libx264 -crf 26 -preset slow -pix_fmt yuv420p \
    -movflags +faststart "$SITE/hero.mp4"
run ffmpeg -loglevel error -y -ss "$LEAD" -i "$BUILD/hero.mp4" -an -c:v libvpx-vp9 -crf 38 -b:v 0 -row-mt 1 "$SITE/hero.webm"
run ffmpeg -loglevel error -y -ss "$LEAD" -i "$BUILD/hero.mp4" \
    -vf "fps=10,scale=1100:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];[b][p]paletteuse=dither=none:diff_mode=rectangle" \
    "$STILLS/hero.gif"
ls -lh "$STILLS" "$SITE"
