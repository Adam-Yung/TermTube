"""The video player says once when the processor is decoding, instead of leaving a slideshow unexplained."""

from functools import partial

import pytest

from src import player
from src.tui.screens import watch_decoding
from src.tui.screens.watch_decoding import DecodingCheck, software_notice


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
