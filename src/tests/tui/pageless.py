"""What the tests of the list without pages share: its rows, what is on screen, and whether that is whole."""

from rich.cells import cell_len

from src.tests.fakes import silence_detail_workers, silence_empty_feed_modal
from src.tests.tui.layout_data import LONG
from src.tests.tui.waits import settle, until
from src.tui.widgets.pageless_list import PagelessList

SIZES = [(80, 24), (120, 40), (180, 50), (97, 31), (70, 9), (80, 12)]
SIZE_IDS = [f"{w}x{h}" for w, h in SIZES]


def offline(monkeypatch):
    """Home answers with 100 rows, details with none."""
    silence_detail_workers(monkeypatch)
    silence_empty_feed_modal(monkeypatch)
    monkeypatch.setattr("src.ytdlp.fetch_page_batch", lambda *a, **k: entries(100, "h"))


def entries(count, prefix="v", start=0):
    return [
        {"id": f"{prefix}{i:09d}", "title": f"{prefix} {i} 夜の散歩 🎵 {LONG}", "uploader": "A Channel With Long Name",
         "duration": 3700, "view_count": 1_234_567, "upload_date": "20250101"}
        for i in range(start, start + count)
    ]


def ids(count, prefix="v"):
    return [e["id"] for e in entries(count, prefix)]


def drawn(panel):
    return [row for row in panel._lv.children if row.display]


def shown(panel):
    return [row.entry["id"] for row in drawn(panel)]


def line(panel) -> str:
    return panel.query_one("PageIndicator").render().plain


def selected_top(panel) -> int:
    """How far down the list the selected row is drawn."""
    return panel._lv.highlighted_child.region.y - panel._lv.content_region.y


def problems(panel) -> list[str]:
    """What breaks the rule: whole rows that fill the list, no text cut by the box, the same rows as the panel says."""
    area, rows = panel._lv.content_region, drawn(panel)
    found = [] if shown(panel) == [e["id"] for e in panel.shown_entries] else ["rows differ from shown_entries"]
    used = sum(row.region.height for row in rows)
    if used != area.height and len(rows) < panel.loaded_count and not panel.filter_active:
        found.append(f"{used} of {area.height} rows used")
    if panel._lv.scroll_y or panel._list_height() != area.height:
        found.append("scrolled, or cut for another height")
    for row in rows:
        text = row.query_one("Static")
        lines = text.visual.plain.split("\n")
        if not area.contains_region(row.region) or row.region.height < min(2, area.height):
            found.append(f"{row.region} not whole inside {area}")
        if len(lines) > text.size.height or any(cell_len(one) > text.size.width for one in lines):
            found.append(f"{lines} do not fit {text.size}")
    if sum(row.has_class("-highlight") for row in rows) != 1:
        found.append("not one highlighted row")
    return found


async def fits(pilot, panel):
    await until(pilot, lambda: not problems(panel))
    await pilot.pause()
    assert problems(panel) == []


async def seeded(app, pilot, count=100, **options):
    await settle(app, pilot)
    panel = app.screen._list()
    assert type(panel) is PagelessList
    panel.clear_and_set_loading()
    if options:
        panel.set_view_options(**options)
    panel.add_entries(entries(count))
    panel.load_page(1)
    app.screen._feed_cursor = FeedStub(exhausted=True)
    await fits(pilot, panel)
    return panel


class FeedStub:
    """The open feed: nothing more, or one batch once ``gate`` opens."""

    closed = False

    def __init__(self, gate=None, error=None, *, exhausted=False):
        self._gate, self._error, self.exhausted = gate, error, exhausted

    def take(self, _count, _skip):
        self._gate.wait(10)
        if self._error:
            raise self._error
        return entries(40, "w")

    def close(self):
        pass
