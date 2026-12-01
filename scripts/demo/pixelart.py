"""Pixel-art thumbnails for the demo's fictional videos and channels, drawn with PIL from a seed.

Each scene is painted on a 64x36 canvas and scaled up without smoothing, so the half-block thumbnails in the terminal
show clean pixels. The same id always gives the same picture.
"""

from __future__ import annotations

import random
from pathlib import Path

from PIL import Image, ImageDraw

W, H = 64, 36
SCALE = 10

_SKIES = {
    "sunset": [(38, 20, 71), (125, 44, 90), (231, 99, 79), (252, 186, 98)],
    "space": [(6, 6, 20), (14, 12, 40), (24, 18, 60)],
    "kitchen": [(250, 226, 190), (240, 206, 160)],
    "terminal": [(14, 16, 22), (14, 16, 22)],
    "mountains": [(120, 180, 230), (180, 215, 240), (230, 240, 245)],
    "synth": [(20, 4, 40), (70, 10, 90), (200, 40, 140)],
    "ocean": [(8, 30, 70), (12, 60, 110), (20, 100, 150)],
    "city": [(10, 8, 30), (40, 20, 70), (90, 30, 100)],
}


def _gradient(draw: ImageDraw.ImageDraw, colors: list[tuple[int, int, int]], bottom: int) -> None:
    for y in range(bottom):
        t = y / max(bottom - 1, 1) * (len(colors) - 1)
        i = min(int(t), len(colors) - 2)
        f = t - i
        a, b = colors[i], colors[i + 1]
        draw.line([(0, y), (W, y)], fill=tuple(int(a[k] + (b[k] - a[k]) * f) for k in range(3)))


def _stars(draw, rng: random.Random, count: int, bottom: int) -> None:
    for _ in range(count):
        draw.point((rng.randrange(W), rng.randrange(bottom)), fill=rng.choice([(255, 255, 255), (200, 210, 255)]))


def _ridge(draw, rng: random.Random, base: int, rough: int, color) -> None:
    y = base
    for x in range(W):
        y = max(base - rough, min(base + rough, y + rng.choice((-1, 0, 0, 1))))
        draw.line([(x, y), (x, H)], fill=color)


def _sunset(draw, rng):
    _gradient(draw, _SKIES["sunset"], H)
    cx = rng.randrange(18, 46)
    draw.ellipse([cx - 7, 14, cx + 7, 28], fill=(255, 220, 120))
    _ridge(draw, rng, 27, 2, (60, 30, 60))
    draw.rectangle([0, 30, W, H], fill=(30, 20, 50))
    draw.rectangle([cx - 1, 9, cx + 1, 30], fill=(240, 240, 230))  # the lighthouse
    draw.point((cx, 8), fill=(255, 250, 180))


def _space(draw, rng):
    _gradient(draw, _SKIES["space"], H)
    _stars(draw, rng, 40, H)
    cx, cy, r = rng.randrange(20, 44), rng.randrange(12, 24), rng.randrange(7, 11)
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=rng.choice([(220, 120, 70), (90, 160, 220), (170, 110, 200)]))
    draw.ellipse([cx - r - 5, cy - 2, cx + r + 5, cy + 2], outline=(230, 220, 180))


def _kitchen(draw, rng):
    _gradient(draw, _SKIES["kitchen"], H)
    draw.rectangle([0, 26, W, H], fill=(120, 80, 50))
    cx = rng.randrange(20, 44)
    draw.ellipse([cx - 14, 14, cx + 14, 32], fill=(250, 250, 245))
    draw.ellipse([cx - 11, 16, cx + 11, 28], fill=rng.choice([(230, 160, 60), (200, 70, 50), (240, 200, 80)]))
    for i in range(3):
        draw.line([(cx - 6 + i * 6, 4), (cx - 4 + i * 6, 12)], fill=(255, 255, 255))


def _terminal(draw, rng):
    _gradient(draw, _SKIES["terminal"], H)
    draw.rectangle([3, 3, W - 4, H - 4], outline=(80, 90, 110))
    draw.rectangle([3, 3, W - 4, 6], fill=(60, 66, 84))
    for i, color in enumerate([(240, 90, 90), (240, 200, 80), (110, 210, 120)]):
        draw.point((6 + i * 3, 4), fill=color)
    for row in range(9, H - 6, 4):
        width = rng.randrange(10, 50)
        draw.line([(7, row), (7 + width, row)], fill=rng.choice([(110, 210, 120), (220, 60, 80), (150, 170, 200)]))
    draw.rectangle([7, H - 8, 9, H - 6], fill=(230, 230, 230))


def _mountains(draw, rng):
    _gradient(draw, _SKIES["mountains"], H)
    for base, color in ((18, (110, 120, 150)), (24, (70, 100, 90)), (30, (40, 70, 50))):
        _ridge(draw, rng, base, 4, color)
    peak = rng.randrange(16, 48)
    draw.polygon([(peak - 10, 22), (peak, 8), (peak + 10, 22)], fill=(150, 150, 175))
    draw.polygon([(peak - 3, 12), (peak, 8), (peak + 3, 12)], fill=(250, 250, 255))


def _synth(draw, rng):
    _gradient(draw, _SKIES["synth"], 20)
    draw.rectangle([0, 20, W, H], fill=(15, 0, 30))
    draw.ellipse([22, 4, 42, 24], fill=(255, 120, 80))
    for y in range(8, 20, 3):
        draw.line([(22, y), (42, y)], fill=(70, 10, 90))
    for x in range(-48, W + 48, 16):
        draw.line([(32, 20), (x, H)], fill=(230, 60, 200))
    for y in (23, 27, 33):
        draw.line([(0, y), (W, y)], fill=(230, 60, 200))


def _ocean(draw, rng):
    _gradient(draw, _SKIES["ocean"], H)
    for _ in range(14):
        x, y = rng.randrange(W), rng.randrange(H)
        draw.point((x, y), fill=(120, 240, 255))
    fish = rng.randrange(14, 40)
    draw.ellipse([fish, 14, fish + 18, 22], fill=(60, 140, 180))
    draw.polygon([(fish, 18), (fish - 5, 14), (fish - 5, 22)], fill=(60, 140, 180))
    draw.rectangle([0, 32, W, H], fill=(194, 170, 120))


def _lit_windows(draw, rng: random.Random, x: int, w: int, top: int) -> None:
    lit = [(wx, wy) for wy in range(top + 2, H - 1, 3) for wx in range(x + 1, x + w - 1, 2) if rng.random() < 0.45]
    for point in lit:
        draw.point(point, fill=rng.choice([(255, 210, 90), (80, 220, 255), (255, 80, 180)]))


def _city(draw, rng):
    _gradient(draw, _SKIES["city"], H)
    _stars(draw, rng, 10, 12)
    x = 0
    while x < W:
        w, h = rng.randrange(5, 11), rng.randrange(10, 26)
        draw.rectangle([x, H - h, x + w - 1, H], fill=(20, 18, 40))
        _lit_windows(draw, rng, x, w, H - h)
        x += w + 1


_SCENES = {
    "sunset": _sunset, "space": _space, "kitchen": _kitchen, "terminal": _terminal,
    "mountains": _mountains, "synth": _synth, "ocean": _ocean, "city": _city,
}


def render(scene: str, seed: str, *, square: bool = False) -> Image.Image:
    """The scene for ``seed``, scaled up with hard edges; ``square`` crops the middle for a channel avatar."""
    image = Image.new("RGB", (W, H))
    _SCENES[scene](ImageDraw.Draw(image), random.Random(seed))
    if square:
        image = image.crop(((W - H) // 2, 0, (W + H) // 2, H))
    return image.resize((image.width * SCALE, image.height * SCALE), Image.NEAREST)


def write(scene: str, seed: str, path: Path, *, square: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    render(scene, seed, square=square).save(path, "JPEG", quality=92)
