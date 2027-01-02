"""AudioController: state lives on the app, screens mirror it through messages."""

import asyncio
import threading
from unittest.mock import MagicMock, patch

import pytest
from textual.screen import Screen

from src.sponsorblock import Segment
from src.tests.tui.waits import until
from src.tui.audio_controller import AudioController, _socket_for
from src.tui.segment_skip import SegmentSkipper

ENTRY = {"id": "AAAAAAAAAAA", "title": "First"}
OTHER = {"id": "BBBBBBBBBBB", "title": "Second"}


class Recorder(Screen):
    """A screen with no widgets that records the audio messages it receives."""

    def __init__(self):
        super().__init__()
        self.seen = []

    def on_player_state_updated(self, message):
        self.seen.append(("progress", message.pos, message.playing))

    def on_audio_track_changed(self, message):
        self.seen.append(("track", message.entry["id"]))

    def on_audio_queue_changed(self, message):
        self.seen.append(("queue", message.queue_len))


@pytest.fixture
def audio(app, mock_mpv_ipc, tmp_path, monkeypatch):
    monkeypatch.setattr("src.history.HISTORY_PATH", tmp_path / "history.json")
    monkeypatch.setattr(AudioController, "_launch_worker", lambda *a, **k: None)
    monkeypatch.setattr("src.tui.audio_controller.cleanup_ipc", lambda path: None)
    return app


def fake_proc():
    proc = MagicMock()
    proc.poll.return_value = None
    return proc


async def test_every_screen_receives_progress_while_screens_are_pushed(audio):
    async with audio.run_test(size=(100, 30)) as pilot:
        controller = audio.audio
        controller.play_audio(ENTRY)
        controller._proc = fake_proc()
        covering = Recorder()
        await audio.push_screen(covering)
        await asyncio.to_thread(controller.poll_once, controller._session)
        main = audio.screen_stack[1]
        await until(pilot, lambda: ("progress", 10.0, True) in covering.seen)
        await until(pilot, lambda: main.query_one("#detail-panel").action_bar._pos == 10.0)
        assert main.query_one("#detail-panel").action_bar._pos == 10.0
        audio.pop_screen()
        await pilot.pause(0.1)
        assert controller.is_playing and controller.progress == (10.0, 300.0, False)


async def test_play_stops_old_track_on_its_own_socket_before_the_session_moves(audio, mock_mpv_ipc):
    send, _ = mock_mpv_ipc
    async with audio.run_test(size=(100, 30)) as pilot:
        controller = audio.audio
        controller.play_audio(ENTRY)
        first_session = controller._session
        controller._proc = fake_proc()
        controller.play_audio(OTHER)
        await until(pilot, lambda: send.called)
        quits = [c for c in send.call_args_list if c.args[0] == {"command": ["quit"]}]
        assert [c.kwargs["socket_path"] for c in quits] == [_socket_for(first_session)]
        assert controller._session == first_session + 1 and controller.entry is OTHER
        assert _socket_for(controller._session) != _socket_for(first_session)


async def test_stop_broadcasts_and_clears_queue(audio):
    async with audio.run_test(size=(100, 30)) as pilot:
        controller = audio.audio
        recorder = Recorder()
        await audio.push_screen(recorder)
        controller.play_audio(ENTRY)
        controller.enqueue_audio(OTHER)
        await pilot.pause(0.1)
        assert ("track", "AAAAAAAAAAA") in recorder.seen and ("queue", 1) in recorder.seen
        controller.stop_audio()
        await pilot.pause(0.1)
        assert ("progress", 0.0, False) in recorder.seen
        assert not controller.is_playing and controller.queue == ()


async def test_enqueue_skip_and_can_enqueue(audio):
    async with audio.run_test(size=(100, 30)):
        controller = audio.audio
        assert not controller.can_enqueue(OTHER)
        controller.enqueue_audio(ENTRY)
        assert controller.entry is ENTRY
        assert controller.can_enqueue(OTHER) and not controller.can_enqueue(ENTRY)
        controller.enqueue_audio(OTHER)
        controller.enqueue_audio(OTHER)
        assert controller.queue == (OTHER,) and not controller.can_enqueue(OTHER)
        controller.skip_audio()
        assert controller.entry is OTHER and controller.queue == ()


async def test_a_stale_launch_failure_does_not_stop_the_newer_track(audio):
    async with audio.run_test(size=(100, 30)):
        controller = audio.audio
        controller.play_audio(ENTRY)
        old_session = controller._session
        controller._proc = fake_proc()
        controller.play_audio(OTHER)
        controller._stop_if_current(old_session)
        assert controller.is_playing and controller.entry is OTHER


async def test_history_is_recorded_once_on_the_first_successful_poll(audio):
    async with audio.run_test(size=(100, 30)) as pilot:
        controller = audio.audio
        controller.play_audio(ENTRY)
        controller._proc = fake_proc()
        with patch("src.history.add") as add:
            for _ in range(3):
                await asyncio.to_thread(controller.poll_once, controller._session)
            await pilot.pause(0.1)
        assert add.call_count == 1
        assert add.call_args.args[0] == ENTRY


THIRD = {"id": "CCCCCCCCCCC", "title": "Third"}


async def test_previous_returns_through_the_tracks_already_played(audio):
    async with audio.run_test(size=(100, 30)):
        controller = audio.audio
        controller.play_many([ENTRY, OTHER, THIRD])
        assert not controller.has_previous
        controller.skip_audio()
        controller.skip_audio()
        controller.previous_audio()
        assert controller.entry is OTHER and controller.queue == (THIRD,)
        controller.previous_audio()
        assert controller.entry is ENTRY and controller.queue == (OTHER, THIRD)
        controller.previous_audio()
        assert controller.entry is ENTRY and not controller.has_previous


async def test_a_finished_track_is_the_previous_one(audio):
    async with audio.run_test(size=(100, 30)):
        controller = audio.audio
        controller.play_many([ENTRY, OTHER])
        controller._on_finished(ENTRY, controller._session)
        controller.previous_audio()
        assert controller.entry is ENTRY and controller.queue == (OTHER,)


async def test_stop_and_a_new_playlist_forget_the_played_tracks(audio):
    async with audio.run_test(size=(100, 30)):
        controller = audio.audio
        controller.play_many([ENTRY, OTHER])
        controller.skip_audio()
        controller.play_many([THIRD, ENTRY])
        assert not controller.has_previous
        controller.skip_audio()
        controller.stop_audio()
        controller.play_audio(OTHER)
        assert not controller.has_previous


async def test_the_less_than_key_plays_the_previous_track(audio):
    async with audio.run_test(size=(120, 40)) as pilot:
        await pilot.pause(0.5)
        controller = audio.audio
        controller.play_many([ENTRY, OTHER])
        controller.skip_audio()
        controller._proc = fake_proc()
        await pilot.press("<")
        assert controller.entry is ENTRY


async def test_an_unchanged_poll_does_not_repaint_the_screen(audio):
    async with audio.run_test(size=(100, 30)) as pilot:
        controller = audio.audio
        controller.play_audio(ENTRY)
        controller._proc = fake_proc()
        await asyncio.to_thread(controller.poll_once, controller._session)
        await pilot.pause(0.3)
        main = audio.screen
        with patch.object(main, "refresh", wraps=main.refresh) as repaint:
            for _ in range(3):
                await asyncio.to_thread(controller.poll_once, controller._session)
                await pilot.pause(0.1)
        assert repaint.call_count == 0


async def test_a_segment_just_ahead_is_skipped_before_the_next_poll_is_due(audio, mock_mpv_ipc, monkeypatch):
    send, poll = mock_mpv_ipc
    monkeypatch.setattr("src.tui.audio_controller.POLL_INTERVAL_S", 60.0)
    monkeypatch.setattr("src.tui.segment_skip.POLL_INTERVAL_S", 60.0)
    monkeypatch.setattr(type(audio.config), "sponsorblock_auto_skip", property(lambda self: True))
    async with audio.run_test(size=(100, 30)) as pilot:
        controller = audio.audio
        controller.play_audio(ENTRY)
        controller._proc = fake_proc()
        controller._skipper = SegmentSkipper([Segment(start=10.2, end=20.0, category="sponsor")])
        poll.side_effect = [(10.0, 300.0, False), (10.3, 300.0, False)]
        await asyncio.to_thread(controller.poll_once, controller._session)
        skip = {"command": ["seek", 20.0, "absolute"]}
        await until(pilot, lambda: any(c.args[0] == skip for c in send.call_args_list))


async def test_stop_never_waits_for_the_player_on_the_ui_thread(audio, mock_mpv_ipc):
    send, _ = mock_mpv_ipc
    threads = []
    send.side_effect = lambda *args, **kwargs: threads.append(threading.get_ident())
    async with audio.run_test(size=(100, 30)) as pilot:
        controller = audio.audio
        controller.play_audio(ENTRY)
        controller._proc = proc = fake_proc()
        proc.wait.side_effect = lambda **kwargs: threads.append(threading.get_ident())
        controller.stop_audio()
        await until(pilot, lambda: len(threads) == 2)
        assert threading.get_ident() not in threads


async def test_a_late_poll_does_not_restart_the_bar_after_stop(audio):
    async with audio.run_test(size=(100, 30)):
        controller = audio.audio
        controller.play_audio(ENTRY)
        controller.stop_audio()
        controller._publish_progress(controller._session, 1.0, 30.0, False)
        assert controller.progress is None


async def test_finishing_a_track_releases_its_pooled_socket(audio):
    async with audio.run_test(size=(100, 30)):
        controller = audio.audio
        controller.play_audio(ENTRY)
        with patch("src.player.close_persistent_socket") as close:
            controller._on_finished(ENTRY, controller._session)
            close.assert_called_once_with(_socket_for(controller._session))


class HeldCommand:
    """Hold the first command off-thread so a second key can queue or Stop can discard it."""

    def __init__(self):
        self.ui = threading.get_ident()
        self.release = threading.Event()
        self.sent = []

    def __call__(self, cmd, *, socket_path):
        thread = threading.get_ident()
        self.sent.append((thread, socket_path, cmd["command"]))
        if thread != self.ui:
            assert self.release.wait(5)


@pytest.mark.parametrize("video", [False, True])
@pytest.mark.parametrize("stop", [False, True])
async def test_transport_keys_run_in_order_off_thread_and_drop_on_stop(audio, mock_mpv_ipc, monkeypatch, video, stop):
    from src.tui.screens.watch_modal import WatchModal

    held = HeldCommand()
    mock_mpv_ipc[0].side_effect = held
    monkeypatch.setattr(WatchModal, "on_mount", lambda self: None)
    async with audio.run_test(size=(100, 30)) as pilot:
        if video:
            modal = WatchModal(ENTRY)
            await audio.push_screen(modal)
            pause, seek = modal.action_pause_toggle, modal.action_seek
            percent, end = modal.action_seek_pct, modal.action_stop
            path = modal._socket
        else:
            ctl = audio.audio
            ctl.play_audio(ENTRY)
            pause, seek = ctl.toggle_audio_pause, ctl.seek_audio
            percent, end = ctl.seek_audio_percent, ctl.stop_audio
            path = _socket_for(ctl._session)
        try:
            pause()
            await until(pilot, lambda: held.sent)
            assert held.sent[0][0] != held.ui
            seek(5)
            percent(30)
            if stop:
                end()
        finally:
            held.release.set()
        await audio.workers.wait_for_complete()
        commands = [["cycle", "pause"]]
        if not stop:
            commands.extend([["seek", 5, "relative"], ["seek", 30, "absolute-percent"]])
        assert held.sent == [(held.sent[0][0], path, command) for command in commands]


async def test_replacing_an_exited_track_discards_its_queued_seek(audio, mock_mpv_ipc):
    held = HeldCommand()
    mock_mpv_ipc[0].side_effect = held
    async with audio.run_test(size=(100, 30)) as pilot:
        ctl = audio.audio
        ctl.play_audio(ENTRY)
        try:
            ctl.toggle_audio_pause()
            await until(pilot, lambda: held.sent)
            ctl.seek_audio(5)
            ctl._play_pending = False  # the previous mpv exited before the UI handled completion
            ctl.play_audio(OTHER)
        finally:
            held.release.set()
        await audio.workers.wait_for_complete()
        assert len(held.sent) == 1


@pytest.mark.parametrize("failed", [False, True])
async def test_finished_or_failed_audio_rejects_late_progress(audio, failed):
    async with audio.run_test(size=(100, 30)):
        ctl = audio.audio
        ctl.play_audio(ENTRY)
        session = ctl._session
        if failed:
            ctl._on_failed(ENTRY, 1, "error", session)
        else:
            ctl._on_finished(ENTRY, session)
        with patch.object(ctl, "_broadcast") as broadcast:
            ctl._publish_progress(session, 4.0, 30.0, False)
            broadcast.assert_not_called()
        assert ctl.progress is None and not ctl.is_playing


async def test_old_poll_does_not_consume_a_new_tracks_skip(audio, mock_mpv_ipc, monkeypatch):
    send, _ = mock_mpv_ipc
    monkeypatch.setattr(type(audio.config), "sponsorblock_auto_skip", property(lambda self: True))
    async with audio.run_test(size=(100, 30)):
        ctl = audio.audio
        ctl.play_audio(ENTRY)
        with patch.object(ctl, "_publish_progress", lambda *args: _replace_with_sponsor(ctl)):
            await asyncio.to_thread(ctl.poll_once, ctl._session)
        assert not send.called
        assert ctl._skipper.take(10.0) is not None


def _replace_with_sponsor(ctl):
    ctl.play_audio(OTHER)
    ctl._skipper = SegmentSkipper([Segment(start=8.0, end=20.0, category="sponsor")])
