"""Thumbnail files: resolve/download a JPEG, validate it, render PIL half-block ANSI art."""

from __future__ import annotations

import os
import re
import shutil
import threading
from pathlib import Path

from src import logger
from src.cache import CACHE_DIR, THUMB_DIR
from src.entries import Entry
from src.local_files import is_local_id
from src.plat import IS_WINDOWS, prune_dir

RENDERED_DIR = CACHE_DIR / "rendered"


# One directory per process under a fixed root, so that a later start can find what a killed session left.
_PRIVATE_ROOT = CACHE_DIR / "incognito"
_private = False
_private_dir: Path | None = None
_discarded = False


def set_private(on: bool) -> None:
    """Incognito: new images go to a throwaway directory. Cached ones are still read."""
    global _private, _private_dir, _discarded
    _private = on
    if not on:
        return
    _private_dir, _discarded = _PRIVATE_ROOT / str(os.getpid()), False
    try:
        _private_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    except OSError:
        _discarded = True  # nowhere to put them: store none rather than use the normal cache


def discard_private() -> None:
    """Remove the throwaway directory and accept no more. Only on exit: an image on screen re-reads its file."""
    global _discarded
    if _private_dir:
        _discarded = True
        shutil.rmtree(_private_dir, ignore_errors=True)


def _running(name: str) -> bool:
    """Whether ``name`` is the pid of a live process. Always False on Windows, where signal 0 is not a probe."""
    if IS_WINDOWS or not name.isdigit():
        return False
    try:
        os.kill(int(name), 0)
    except PermissionError:
        return True
    except (OSError, OverflowError):
        return False
    return True


def sweep_private() -> None:
    """Startup: remove the directories of sessions that were killed before they could."""
    if not _PRIVATE_ROOT.is_dir():
        return
    for directory in _PRIVATE_ROOT.iterdir():
        if not _running(directory.name):
            shutil.rmtree(directory, ignore_errors=True)


def _placed(cached: Path) -> Path:
    """Where to read or write the image whose normal cache file is ``cached``."""
    if not _private or cached.exists():
        return cached
    # Under the null device nothing can be created, so a late worker cannot bring the directory back.
    return (Path(os.devnull) if _discarded else _private_dir) / cached.name


def _ensure_rendered_dir() -> None:
    try:
        RENDERED_DIR.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass


def _cache_name(video_id: str) -> str:
    # The suffix changes when local frames are picked differently, so pictures cached by an older version are remade.
    return f"{video_id}.2" if is_local_id(video_id) else video_id


def _rendered_cache_path(video_id: str, cols: int, rows: int, fmt: str) -> Path:
    return _placed(RENDERED_DIR / f"{_cache_name(video_id)}_{cols}x{rows}_{fmt}.ansi")


def _thumb_path(video_id: str) -> Path:
    return _placed(THUMB_DIR / f"{_cache_name(video_id)}.jpg")


def _into_cache(video_id: str, source: Path) -> Path:
    """The cached copy of ``source`` (made if absent), or ``source`` itself when it cannot be copied."""
    dest = _thumb_path(video_id)
    if dest.exists():
        return dest
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, dest)
        return dest
    except OSError:
        return source


def _beside_media(entry: Entry) -> Path | None:
    """The image yt-dlp wrote next to the downloaded file."""
    local_path = entry.get("_local_path")
    if not local_path:
        return None
    media = Path(local_path)
    if not media.exists():
        return None
    candidates = (media.with_suffix(ext) for ext in (".jpg", ".webp", ".png"))
    return next((c for c in candidates if c.exists()), None)


def _resolve_local_thumb(video_id: str, entry: Entry) -> Path | None:
    """Find the thumbnail of a downloaded file and copy it into the cache."""
    own = entry.get("_thumb_path")  # the library index already knows the image next to the file
    source = Path(own) if own and Path(own).exists() else _beside_media(entry)
    if source:
        return _into_cache(video_id, source)
    if is_local_id(video_id) and entry.get("_local_path"):
        from src import local_media

        return local_media.thumbnail(entry, _thumb_path(video_id))
    return None


def _fetch_candidate(video_id: str, url: str, dest: Path, insecure: bool) -> bool:
    """Download one URL to ``dest``; True when it left a decodable image there. Nobody sees half a file."""
    from src.thumbnail_http import download_thumbnail

    part = dest.with_name(f".{threading.get_ident()}.{dest.name}")
    try:
        if not download_thumbnail(url, str(part), insecure=insecure):
            logger.debug("Thumbnail download failed for %s: %s", video_id, url.split("?")[0])
            return False
        if validate_thumb(part):
            part.replace(dest)
            logger.debug("Downloaded thumbnail for %s", video_id)
            return True
        logger.debug("Thumbnail for %s is not a decodable image; dropped", video_id)
    except Exception as exc:
        logger.debug("Thumbnail download error for %s: %s", video_id, exc)
    finally:
        part.unlink(missing_ok=True)
    return False


def download(video_id: str, url: str, *, insecure: bool = False) -> Path | None:
    """Download a thumbnail to the cache. Returns its path, or None if the download failed or is not an image."""
    if not url or is_local_id(video_id):
        return None
    dest = _thumb_path(video_id)
    if dest.exists():
        return dest
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        logger.debug("Thumbnail cache dir create failed for %s: %s", video_id, exc)
        return None

    # The extractor's URL can be a signed variant the CDN refuses; the plain id URL needs no signature.
    urls = [url]
    if _VIDEO_ID.fullmatch(video_id) and _YTIMG_URL.format(video_id) != url:
        urls.append(_YTIMG_URL.format(video_id))
    for candidate in urls:
        if _fetch_candidate(video_id, candidate, dest, insecure):
            return dest
    return None


def ensure_thumb_jpeg(
    video_id: str, entry: Entry | None = None, *, url: str | None = None, insecure: bool = False
) -> Path | None:
    """Return a thumbnail path: disk cache, then library sidecar, then download.

    Pass `url` for channel avatars, `entry` for video thumbnails.
    """
    local = _thumb_path(video_id)
    if local.exists():
        return local
    if entry:
        found = _resolve_local_thumb(video_id, entry)
        if found and found.exists():
            return found
    dl_url = url or (best_thumb_url(entry) if entry else "")
    if dl_url:
        result = download(video_id, dl_url, insecure=insecure)
        if result and result.exists():
            return result
    return None


def _card_file(video_id: str) -> Path:
    return _thumb_path(f"{video_id}.card")


def has_card_picture(video_id: str) -> bool:
    """True when a picture good enough for a card is on disk, so that showing it asks nobody."""
    return _thumb_path(video_id).exists() or _card_file(video_id).exists()


def card_picture(video_id: str, entry: Entry, *, insecure: bool = False) -> Path | None:
    """The picture of a card: the one the detail pane uses when it is on disk, else a small one of its own.

    The small file does not take the place of the other, which would be blurred in the detail pane.
    """
    if not video_id or video_id.startswith("__") or entry.get("_is_folder"):
        return None
    if (full := _thumb_path(video_id)).exists():
        return full
    if (small := _card_file(video_id)).exists():
        return small
    if found := _resolve_local_thumb(video_id, entry):
        return found
    if is_local_id(video_id):
        return None
    return download(f"{video_id}.card", small_thumb_url(entry), insecure=insecure)


def validate_thumb(path: Path | None) -> bool:
    """Return True if PIL can fully decode the file."""
    if not path or not path.exists():
        return False
    try:
        from PIL import Image as _PILImage
        with _PILImage.open(path) as img:
            img.load()
        return True
    except Exception:
        return False


def _source_image(video_id: str, entry: Entry, insecure: bool) -> Path | None:
    """The image to render: cached, next to the downloaded file, else downloaded."""
    local = _thumb_path(video_id)
    if local.exists():
        return local
    local = _resolve_local_thumb(video_id, entry)
    if local:
        return local
    url = best_thumb_url(entry)
    if not url:
        logger.debug("render_pil_halfblock: no URL for %s", video_id)
        return None
    return download(video_id, url, insecure=insecure)


def _halfblock_row(img, y: int, cols: int) -> str:
    row = ""
    for x in range(cols):
        r1, g1, b1 = img.getpixel((x, y))
        r2, g2, b2 = img.getpixel((x, y + 1))
        row += f"\x1b[38;2;{r1};{g1};{b1}m\x1b[48;2;{r2};{g2};{b2}m\u2580"
    return row + "\x1b[0m"


def _halfblock_art(path: Path, cols: int, rows: int) -> str:
    from PIL import Image as _PILImage

    img = _PILImage.open(path).convert("RGB")
    img = img.resize((cols, rows * 2), _PILImage.LANCZOS)
    return "\n".join(_halfblock_row(img, y, cols) for y in range(0, rows * 2, 2))


def render_pil_halfblock(
    video_id: str,
    entry: Entry,
    *,
    cols: int = 38,
    rows: int = 20,
    insecure: bool = False,
) -> str:
    """Render 24-bit half-block ANSI art (two pixel rows per cell); "" if no image is available.

    Cached on disk per (video_id, cols, rows).
    """
    cache_path = _rendered_cache_path(video_id, cols, rows, "pil")
    if cache_path.exists():
        try:
            return cache_path.read_text(encoding="utf-8")
        except OSError:
            pass

    local = _source_image(video_id, entry, insecure)
    if not local or not local.exists():
        return ""

    try:
        ansi = _halfblock_art(local, cols, rows)
    except Exception as exc:
        logger.debug("PIL halfblock render failed for %s: %s", video_id, exc)
        return ""

    _ensure_rendered_dir()
    try:
        cache_path.write_text(ansi, encoding="utf-8")
    except OSError:
        pass

    return ansi


_VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
_YTIMG_URL = "https://i.ytimg.com/vi/{}/mqdefault.jpg"


def best_thumb_url(entry: Entry) -> str:
    """Thumbnail URL for an entry: the extractor's choice, else derived from the video id.

    The derived URL needs no extraction, so rows that carry only an id (history,
    playlists, queue) still get a thumbnail.
    """
    if entry.get("thumbnail"):
        return entry["thumbnail"]
    thumbs = entry.get("thumbnails") or []
    if thumbs:
        jpgs = [t for t in thumbs if "jpg" in t.get("url", "")]
        return (jpgs or thumbs)[-1].get("url", "")
    vid = entry.get("id", "")
    if _VIDEO_ID.fullmatch(vid) and not entry.get("_is_channel"):
        return _YTIMG_URL.format(vid)
    return ""


_IN_YTIMG = re.compile(r"//i\d*\.ytimg\.com/(?:vi|vi_webp)/([A-Za-z0-9_-]{11})/")
_AVATAR_SIZE = re.compile(r"=s\d+(?=-|$)")
_AVATAR = "=s176"


def small_thumb_url(entry: Entry) -> str:
    """The address of a picture about 320 pixels wide, or of a small avatar; as it is when no smaller one is known.

    Every video has ``mqdefault.jpg``, 320 by 180 and without the signature that ties the listed address to its size.
    """
    url = best_thumb_url(entry)
    if found := _IN_YTIMG.search(url):
        return _YTIMG_URL.format(found[1])
    return _AVATAR_SIZE.sub(_AVATAR, url)


def prune_old_rendered(max_age_days: int = 7, max_count: int = 600) -> None:
    """Delete cached rendered ANSI files older than max_age_days, then cap to max_count."""
    if not RENDERED_DIR.exists():
        return
    expired, capped = prune_dir(RENDERED_DIR, "*.ansi", max_age_days, max_count)
    kept = sum(1 for _ in RENDERED_DIR.glob("*.ansi"))
    logger.debug("prune_old_rendered: %d expired, %d capped, %d kept", expired, capped, kept)
