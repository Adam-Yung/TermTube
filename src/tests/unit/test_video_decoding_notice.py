"""The video player says once when the processor is decoding, instead of leaving a slideshow unexplained."""

import contextlib
import threading
from functools import partial
from types import SimpleNamespace
from unittest.mock import MagicMock, PropertyMock, patch

import pytest

from src import player
from src.tui.screens import watch_decoding
from src.tui.screens.watch_decoding import DecodingCheck, software_notice
from src.tui.screens.watch_modal import WatchModal


def _answer(answers, asked, names, *, socket_path, first_id):
    asked.append(socket_path)
    return list(answers.pop(0) if len(answers) > 1 else answers[0])


@pytest.fixture
def mpv(monkeypatch):
    """What mpv answers for (hwdec-current, video-format), one answer per ask; the last one repeats."""
    answers: list[tuple] = []
    asked: list[str] = []
    monkeypatch.setattr(player.mpv_ipc, "get_properties", partial(_answer, answers, asked))
    return answers, asked


def _answer_when_both_ask(inside, names, *, socket_path, first_id):
    with contextlib.suppress(threading.BrokenBarrierError):  # only one asking is the correct outcome
        inside.wait(0.3)
    return ["no", "av1"]


def _ask(check, times=1):
    return [check.software_codec("sock") for _ in range(times)]


def test_software_decoding_is_reported_once(mpv):
    mpv[0].append(("no", "av1"))
    assert _ask(DecodingCheck(), 3) == ["av1", None, None]
    assert len(mpv[1]) == 1


@pytest.mark.parametrize("answer", [("nvdec", "vp9"), ("no", "mjpeg")], ids=["hardware", "cover-art"])
def test_nothing_is_reported_for_hardware_decoding_or_a_still_picture(mpv, answer):
    mpv[0].append(answer)
    assert _ask(DecodingCheck(), 3) == [None, None, None]
    assert len(mpv[1]) == 1


def test_it_waits_for_the_decoder_to_start(mpv):
    mpv[0].extend([(None, None), ("no", "h264")])
    assert _ask(DecodingCheck(), 2) == [None, "h264"]


def test_it_gives_up_on_a_file_without_video(mpv):
    mpv[0].append((None, None))
    assert _ask(DecodingCheck(), 20) == [None] * 20
    assert len(mpv[1]) == 5


@pytest.mark.parametrize(
    "codec, prefer_av1, linux, expected",
    [
        ("av1", True, True, "Prefer AV1 video"),
        ("av1", False, True, "termtube --update"),
        ("h264", True, True, "termtube --update"),
        ("h264", False, False, "lower quality"),
    ],
)
def test_the_notice_names_the_remedy(monkeypatch, codec, prefer_av1, linux, expected):
    monkeypatch.setattr(watch_decoding, "IS_LINUX", linux)
    notice = software_notice(codec, prefer_av1=prefer_av1)
    assert expected in notice and codec in notice


def test_properties_are_matched_by_request_id_between_events(monkeypatch):
    from src import mpv_ipc

    sent: list[bytes] = []
    replies = (b'{"event":"seek"}\n{"request_id":0,"error":"success"}\n',
               b'{"request_id":101,"error":"success","data":"vp9"}\n',
               b'{"request_id":100,"error":"success","data":"no"}\n')
    monkeypatch.setattr(mpv_ipc, "IS_WINDOWS", False)
    monkeypatch.setattr(mpv_ipc, "_get_persistent_socket", lambda path, timeout: _Socket(sent, list(replies)))
    assert mpv_ipc.get_properties(("hwdec-current", "video-format"), socket_path="s", first_id=100) == ["no", "vp9"]


class _Socket:
    def __init__(self, sent, replies):
        self.sendall = sent.append
        self._replies = replies

    def settimeout(self, timeout):
        pass

    def recv(self, size):
        return self._replies.pop(0)


def test_two_overlapping_polls_report_once(monkeypatch):
    inside = threading.Barrier(2)
    monkeypatch.setattr(player.mpv_ipc, "get_properties", partial(_answer_when_both_ask, inside))
    check, found = DecodingCheck(), []
    polls = [threading.Thread(target=lambda: found.append(check.software_codec("sock"))) for _ in range(2)]
    for poll in polls:
        poll.start()
    for poll in polls:
        poll.join(5)
    assert sorted(found, key=str) == [None, "av1"]


def test_the_video_player_shows_the_warning_once(monkeypatch):
    monkeypatch.setattr(player.mpv_ipc, "get_properties", partial(_answer, [("no", "av1")], []))
    modal = WatchModal({"id": "v", "title": "T"})
    app = SimpleNamespace(config=SimpleNamespace(prefer_av1=False, sponsorblock_auto_skip=False),
                          call_from_thread=MagicMock(), notify=MagicMock())
    with patch.object(WatchModal, "app", new_callable=PropertyMock, return_value=app):
        modal._on_position(2.0, 100.0, False)
        modal._on_position(3.0, 100.0, False)
    shown = [c for c in app.call_from_thread.call_args_list if c.args[0] is app.notify]
    assert len(shown) == 1 and "av1" in shown[0].args[1] and shown[0].kwargs["severity"] == "warning"
