"""The fictional YouTube the demo shows: channels, videos, history, playlists, Library files and SponsorBlock segments.

Every name, title and number here is made up, so screenshots never show a real account or anyone's real videos.
"""

from __future__ import annotations

import hashlib
import time

DAY = 86400

# (handle, display name, subscribers, description, scene for its pixel art)
CHANNELS = [
    ("lofilighthouse", "Lo-Fi Lighthouse", 1_840_000, "Slow beats from a lighthouse at the world's end.", "sunset"),
    ("orbitlab", "Orbit Lab", 932_000, "Rockets, orbits and the maths that gets them there.", "space"),
    ("pixelkitchen", "Pixel Kitchen", 412_000, "Small recipes, cooked slowly, filmed in one take.", "kitchen"),
    ("terminaltuesdays", "Terminal Tuesdays", 268_000, "One command-line tool, every Tuesday.", "terminal"),
    ("trailheaddiaries", "Trailhead Diaries", 655_000, "Long walks in quiet mountains.", "mountains"),
    ("synthgarden", "Synth Garden", 1_120_000, "Modular synths grown from scratch.", "synth"),
    ("deepblueatlas", "Deep Blue Atlas", 2_310_000, "Maps of the ocean floor and the life on it.", "ocean"),
    ("neoncommute", "Neon Commute", 387_000, "City walks after dark, no talking.", "city"),
]

# (channel handle, title, duration in seconds, views, days since upload)
_VIDEOS = [
    ("lofilighthouse", "3 Hours of Rainy Night Lo-Fi to Code To", 10_812, 4_210_000, 12),
    ("orbitlab", "How a Gravity Assist Actually Works", 1_174, 1_380_000, 3),
    ("terminaltuesdays", "I Replaced My Whole Desktop With the Terminal", 942, 512_000, 1),
    ("synthgarden", "Building a Synth Patch From a Single Oscillator", 1_506, 688_000, 6),
    ("deepblueatlas", "The Deepest Map Ever Made of the Pacific", 2_288, 3_020_000, 20),
    ("pixelkitchen", "Perfect Ramen in 20 Minutes, One Pot", 1_203, 845_000, 2),
    ("trailheaddiaries", "Four Days Alone on the Ridge Trail", 3_015, 702_000, 9),
    ("neoncommute", "Tokyo-Style Night Walk, 4K, No Talking", 4_420, 1_150_000, 14),
    ("lofilighthouse", "Lo-Fi for Late Trains", 5_400, 2_090_000, 30),
    ("orbitlab", "Why Rockets Lean Right After Launch", 734, 2_640_000, 45),
    ("terminaltuesdays", "Ten Keyboard Shortcuts That Feel Like Cheating", 611, 930_000, 8),
    ("synthgarden", "Ambient Drone in a Rainstorm", 3_600, 455_000, 25),
    ("deepblueatlas", "Bioluminescence: Living Light in the Dark", 1_455, 4_870_000, 60),
    ("pixelkitchen", "Sourdough for People Who Never Bake", 1_632, 1_210_000, 18),
    ("trailheaddiaries", "Wild Camping Above the Clouds", 1_980, 1_020_000, 33),
    ("neoncommute", "Rainy Neon Alleys, Binaural Sound", 2_710, 640_000, 4),
    ("terminaltuesdays", "Your Shell Prompt Is Lying to You", 845, 377_000, 15),
    ("orbitlab", "Landing on a Comet, Step by Step", 1_388, 1_760_000, 52),
    ("lofilighthouse", "Morning Coffee Jazz Hop", 7_200, 3_300_000, 7),
    ("synthgarden", "The Sound of a 1983 Drum Machine", 959, 520_000, 40),
    ("deepblueatlas", "Whale Songs, Decoded", 1_841, 2_250_000, 11),
    ("pixelkitchen", "Three Breakfasts From One Egg Carton", 702, 390_000, 5),
    ("trailheaddiaries", "Night Hike Under a Full Moon", 2_240, 488_000, 21),
    ("neoncommute", "Last Bus Home, Snowfall Edition", 3_310, 812_000, 27),
    ("terminaltuesdays", "Plain Text Everything: My Notes Setup", 1_120, 604_000, 22),
    ("orbitlab", "Building a Model Rocket That Actually Flies", 1_565, 980_000, 16),
    ("lofilighthouse", "Snow Day Beats", 3_660, 1_430_000, 50),
    ("synthgarden", "Making Music With Only Noise", 1_010, 301_000, 13),
    ("deepblueatlas", "Coral Reefs at Night", 1_299, 1_890_000, 35),
    ("pixelkitchen", "Dumplings From Scratch, No Machines", 1_744, 1_060_000, 24),
    ("trailheaddiaries", "Ten Lessons From a Thousand Miles", 1_388, 540_000, 70),
    ("neoncommute", "Harbour Lights at Midnight", 2_010, 433_000, 38),
]

_DESCRIPTION = (
    "{title}\n\nFrom {channel}. Thanks for watching, and for the kind comments on the last one.\n\n"
    "00:00 Intro\n01:30 The good part\n{mid} The best part\n\nMusic and footage are our own."
)


def _video_id(index: int) -> str:
    """Eleven characters like a YouTube id, stable between runs, and clearly not a real one."""
    return "demo" + hashlib.sha1(f"termtube-demo-{index}".encode()).hexdigest()[:7]


def _channel_id(handle: str) -> str:
    return "UCdemo" + hashlib.sha1(handle.encode()).hexdigest()[:18]


def _channel(handle: str) -> tuple:
    return next(c for c in CHANNELS if c[0] == handle)


def _upload_date(days_ago: int, now: float) -> str:
    return time.strftime("%Y%m%d", time.localtime(now - days_ago * DAY))


def _video(index: int, row: tuple, now: float) -> dict:
    handle, title, duration, views, days_ago = row
    name = _channel(handle)[1]
    vid = _video_id(index)
    mid = time.strftime("%M:%S", time.gmtime(duration // 2))
    return {
        "id": vid, "title": title, "uploader": name, "channel": name, "channel_id": _channel_id(handle),
        "channel_url": f"https://www.youtube.com/channel/{_channel_id(handle)}",
        "duration": duration, "view_count": views, "like_count": views // 31,
        "upload_date": _upload_date(days_ago, now),
        "description": _DESCRIPTION.format(title=title, channel=name, mid=mid),
        "webpage_url": f"https://www.youtube.com/watch?v={vid}", "_scene": _channel(handle)[4],
    }


def videos(now: float | None = None) -> list[dict]:
    """Every fictional video, newest first is not implied: the order is the Home feed's."""
    now = time.time() if now is None else now
    return [_video(i, row, now) for i, row in enumerate(_VIDEOS)]


def channels() -> list[dict]:
    """Subscription rows, shaped like ``ytdlp.fetch_subscribed_channels`` returns them."""
    return [
        {"id": _channel_id(handle), "title": name, "channel": name, "_is_channel": True,
         "subscriber_count": subs, "video_count": sum(1 for v in _VIDEOS if v[0] == handle),
         "channel_url": f"https://www.youtube.com/channel/{_channel_id(handle)}", "_scene": scene}
        for handle, name, subs, _desc, scene in CHANNELS
    ]


def channel_info(channel_id: str) -> dict | None:
    """The channel page header, shaped like ``innertube.fetch_channel_info`` returns it."""
    row = next((c for c in CHANNELS if _channel_id(c[0]) == channel_id), None)
    if row is None:
        return None
    handle, name, subs, desc, _scene = row
    return {
        "channel_url": f"https://www.youtube.com/channel/{channel_id}", "channel": name, "channel_id": channel_id,
        "description": desc, "subscriber_count": subs, "thumbnail": f"demo://avatar/{handle}",
        "uploader_url": f"https://www.youtube.com/@{handle}",
        "video_count": sum(1 for v in _VIDEOS if v[0] == handle), "joined": "Joined Mar 3, 2019", "tabs": ["videos"],
    }


def avatar_ids() -> dict[str, str]:
    """The thumbnail cache name of each channel's avatar (``channel_header._avatar_id``) and its scene."""
    return {"ch_" + _channel_id(c[0]): c[4] for c in CHANNELS}


def channel_videos(channel_id: str) -> list[dict]:
    return [v for v in videos() if v["channel_id"] == channel_id]


def search(query: str) -> list[dict]:
    """Videos whose title or channel holds any word of ``query``; everything when nothing matches."""
    words = [w for w in query.lower().split() if len(w) > 2]
    found = [v for v in videos() if any(w in f"{v['title']} {v['uploader']}".lower() for w in words)]
    return found or videos()


def history(now: float | None = None) -> list[dict]:
    """Local history records (``history.json`` data), spread over the last few days, some with a resume point."""
    now = time.time() if now is None else now
    # (video index, days ago, resume point in seconds or None when watched to the end)
    picks = [(2, 0.2, 310), (0, 0.5, None), (5, 1.1, 640), (9, 1.3, None), (12, 2.4, 95), (4, 3.2, None),
             (7, 4.6, 1200)]
    out = []
    for index, days_ago, resume in picks:
        video = _video(index, _VIDEOS[index], now)
        keys = ("id", "title", "uploader", "channel_id", "duration", "view_count", "upload_date")
        record = {k: video[k] for k in keys}
        record.update(watched_at=now - days_ago * DAY, plays=1 + index % 3,
                      seconds=resume or video["duration"], resume_s=resume, source="local")
        out.append(record)
    return out


def playlists() -> list[tuple[str, list[int]]]:
    """Local playlists: a name and the indexes of its videos."""
    return [("Focus music", [0, 8, 18, 26, 11]), ("Weekend cooking", [5, 13, 21, 29]), ("Space", [1, 9, 17, 25])]


def library() -> list[tuple[int, str]]:
    """Downloaded videos: the index of the video and the kind of file (``audio`` or ``video``)."""
    return [(0, "audio"), (18, "audio"), (8, "audio"), (11, "audio"), (4, "video"), (12, "video")]


_COMMENTS = [
    ("@tidepool", "2 weeks ago", "1.2K", "The part halfway through is why I subscribed. Watched it three times.", True),
    ("@paperlantern", "5 days ago", "342", "Came for the thumbnail, stayed for the whole thing.", False),
    ("@slowmornings", "3 days ago", "97", "This is what I put on while cooking now.\nPlease make a longer one.", False),
    ("@ferryboat", "1 day ago", "41", "Quietly the best thing on my feed this week.", False),
    ("@kettleon", "20 hours ago", "8", "Where was the second shot filmed? It looks like my old street.", False),
    ("@marginalia", "6 hours ago", "", "Saving this for the weekend.", False),
]


def comments(video_id: str) -> list[tuple]:
    """Invented comments, the first one pinned; the same for a video every time."""
    start = sum(map(ord, video_id)) % (len(_COMMENTS) - 1)
    return [_COMMENTS[0], *_COMMENTS[1 + start:], *_COMMENTS[1:1 + start]]


def segments(duration: float) -> list[tuple[float, float, str]]:
    """SponsorBlock segments for any video: a sponsor read and a self-promotion near the end."""
    return [(duration * 0.12, duration * 0.17, "sponsor"), (duration * 0.86, duration * 0.9, "selfpromo")]


SEARCH_HISTORY = ["lofi", "gravity assist", "ramen", "night walk", "synth"]
