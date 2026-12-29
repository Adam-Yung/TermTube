"""Pictures for the cards of the Modern look: half blocks, kitty placeholders or sixels, made in a worker thread."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from io import BytesIO, StringIO
from itertools import count
from pathlib import Path
from random import randrange
from typing import TYPE_CHECKING, NamedTuple

from rich.color import Color
from rich.color_triplet import ColorTriplet
from rich.segment import Segment
from rich.style import Style
from textual.strip import Strip

if TYPE_CHECKING:
    from PIL.Image import Image

EMPTY = "#1a1a20"
KITTY, SIXEL = "kitty", "sixel"

_PLACEHOLDER = "\U0010eeee"
# kitty's row and column marks (rowcolumn-diacritics.txt), the first 96: more than any card is wide.
_MARKS = (
    "\u0305\u030d\u030e\u0310\u0312\u033d\u033e\u033f\u0346\u034a\u034b\u034c\u0350\u0351\u0352\u0357"
    "\u035b\u0363\u0364\u0365\u0366\u0367\u0368\u0369\u036a\u036b\u036c\u036d\u036e\u036f\u0483\u0484"
    "\u0485\u0486\u0487\u0592\u0593\u0594\u0595\u0597\u0598\u0599\u059c\u059d\u059e\u059f\u05a0\u05a1"
    "\u05a8\u05a9\u05ab\u05ac\u05af\u05c4\u0610\u0611\u0612\u0613\u0614\u0615\u0616\u0617\u0657\u0658"
    "\u0659\u065a\u065b\u065d\u065e\u06d6\u06d7\u06d8\u06d9\u06da\u06db\u06dc\u06df\u06e0\u06e1\u06e2"
    "\u06e4\u06e7\u06e8\u06eb\u06ec\u0730\u0732\u0733\u0735\u0736\u073a\u073d\u073f\u0740\u0741\u0743"
)
_CHUNK = 4096
_kitty_ids = count(randrange(1, 1 << 23))


class Art(NamedTuple):
    """A picture ready to draw: what its cells hold, a sixel to write over them, the id of a kitty image they show."""

    lines: list[Strip]
    sixel: str = ""
    kitty_id: int = 0
    sixel_rows: int = 0


def blank_lines(cols: int, rows: int) -> list[Strip]:
    return [Strip.blank(cols, Style(bgcolor=EMPTY)) for _ in range(rows)]


def cell_pixels() -> tuple[int, int]:
    """Width and height of a terminal cell; asked of the terminal before Textual started, 10 by 20 when unknown."""
    try:
        from textual_image._terminal import get_cell_size

        size = get_cell_size()
    except Exception:
        return 10, 20
    return max(1, size.width), max(1, size.height)


def make_art(
    path: Path, cols: int, rows: int, *, protocol: str, whole: bool, write: Callable[[str], None], cut: int = 0
) -> Art:
    """The picture in ``path`` as art of ``cols`` by ``rows`` cells. Raises ``OSError`` for a file that is no image.

    The 16:9 part of it fills the box, which is 16:9 to within a row; ``whole`` shows all of it instead (a channel's
    square avatar). A sixel of ``cut`` rows holds the top of the picture only.
    ``write`` sends a kitty image to the terminal, ahead of the cells that refer to it.
    """
    from PIL import Image

    with Image.open(path) as opened:
        source = opened.convert("RGB")
    cell_width, cell_height = cell_pixels() if protocol else (1, 2)
    size = cols * cell_width, rows * cell_height
    if protocol == KITTY:
        # the terminal scales it, so sending more pixels than the file has only costs time
        shrink = min(1.0, max(source.width / size[0], source.height / size[1]))
        image = _fitted(source, (max(1, round(size[0] * shrink)), max(1, round(size[1] * shrink))), whole)
        return _kitty(image, cols, rows, write)
    image = _fitted(source, size, whole)
    if protocol == SIXEL:
        shown = cut or rows
        image = image.crop((0, 0, image.width, shown * cell_height))
        return Art(blank_lines(cols, rows), sixel=_sixel(image, cols, shown), sixel_rows=shown)
    return Art(_half_blocks(image))


def _fitted(image: Image, size: tuple[int, int], whole: bool) -> Image:
    from PIL import ImageOps
    from PIL.Image import Resampling

    if whole:
        return ImageOps.pad(image, size, Resampling.LANCZOS, color=EMPTY)
    # a 4:3 file has black bars above and below its 16:9 picture
    width = min(image.width, round(image.height * 16 / 9))
    return ImageOps.fit(image, (width, round(width * 9 / 16))).resize(size, Resampling.LANCZOS)


def _half_blocks(image: Image) -> list[Strip]:
    """Two pixel rows per line of cells, neighbours of one colour joined."""
    pixels, width = image.tobytes(), image.width
    return [Strip(list(_runs(pixels, width, y)), width) for y in range(0, image.height, 2)]


def _runs(pixels: bytes, width: int, y: int) -> Iterator[Segment]:
    top, bottom = y * width * 3, (y + 1) * width * 3
    colours = [
        (pixels[top + at:top + at + 3], pixels[bottom + at:bottom + at + 3]) for at in range(0, width * 3, 3)
    ]
    start = 0
    for x in range(1, width + 1):
        if x == width or colours[x] != colours[start]:
            fg, bg = colours[start]
            style = Style.from_color(Color.from_triplet(ColorTriplet(*fg)), Color.from_triplet(ColorTriplet(*bg)))
            yield Segment("▀" * (x - start), style)
            start = x


def _kitty(image: Image, cols: int, rows: int, write: Callable[[str], None]) -> Art:
    """Send the image and return the cells that show it: the text colour names the image, the marks the part of it."""
    from base64 import b64encode

    image_id = next(_kitty_ids) % ((1 << 24) - 1) + 1
    data = BytesIO()
    image.save(data, format="png", compress_level=2)
    payload = b64encode(data.getvalue()).decode("ascii")
    chunks = [payload[at:at + _CHUNK] for at in range(0, len(payload), _CHUNK)]
    last = len(chunks) - 1
    sent = [f"\x1b_Gi={image_id},f=100,q=2,m={int(n < last)};{chunk}\x1b\\" for n, chunk in enumerate(chunks)]
    # one write, so that no frame of the app can land between the pieces
    write("".join(map(_through_tmux, [*sent, f"\x1b_Ga=p,U=1,i={image_id},c={cols},r={rows},q=2\x1b\\"])))
    red, green, blue = image_id >> 16, image_id >> 8 & 255, image_id & 255
    style = Style(color=Color.from_rgb(red, green, blue), bgcolor=EMPTY)
    lines = [
        Strip([Segment("".join(_PLACEHOLDER + _MARKS[y] + _MARKS[x] for x in range(cols)), style)], cols)
        for y in range(rows)
    ]
    return Art(lines, kitty_id=image_id)


def kitty_delete(image_id: int) -> str:
    """The message that removes an image and its data from the terminal."""
    return _through_tmux(f"\x1b_Ga=d,d=I,i={image_id},q=2\x1b\\")


def _through_tmux(message: str) -> str:
    """tmux swallows a graphics message that is not in its passthrough envelope; elsewhere it stays as it is."""
    from textual_image._tmux import maybe_tmux_escape

    return maybe_tmux_escape(message)


def _sixel(image: Image, cols: int, rows: int) -> str:
    """The sixel data alone, taken from what the library would print."""
    from rich.console import Console
    from textual_image.renderable import SixelImage

    console = Console(file=StringIO(), width=cols, height=rows, legacy_windows=False)
    segments = console.render(SixelImage(image, cols, rows), console.options.update(width=cols, height=rows))
    return next((segment.text for segment in segments if segment.text.startswith("\x1bP")), "")
