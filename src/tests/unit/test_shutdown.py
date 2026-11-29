"""TermTube must not outlive its terminal: a minimal Textual app wired with the real exit handlers, on a real pty."""

import os
import signal
import subprocess
import sys
import textwrap
import time
from functools import partial
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="no pty or SIGHUP on Windows")

ROOT = Path(__file__).resolve().parents[3]
CHILD = textwrap.dedent("""
    import asyncio, sys, time
    sys.path.insert(0, {root!r})
    from textual.app import App
    from src import main, shutdown

    shutdown.GRACE_S = 2.0
    shutdown.WATCH_S = 0.2


    class Child(App):
        def on_mount(self):
            self.exits = main._install_exit_handlers(self)
            self.exits.attach(asyncio.get_running_loop())
            open({ready!r}, "w").close()

        async def action_quit(self):
            if {stuck}:
                time.sleep(60)
            open({quit_ran!r}, "w").close()
            self.exit()


    Child().run()
""")


class Terminal:
    def __init__(self, tmp_path, *, controlling=True, stuck=False):
        import pty

        ready, self.quit_ran = tmp_path / "ready", tmp_path / "quit"
        code = CHILD.format(root=str(ROOT), ready=str(ready), quit_ran=str(self.quit_ran), stuck=stuck)
        self.master, slave = pty.openpty()
        argv = [sys.executable, "-c", code]
        if controlling:  # closing the master then sends SIGHUP, as closing a terminal window does
            argv[2] = "import fcntl, termios; fcntl.ioctl(0, termios.TIOCSCTTY, 0)\n" + code
        self.proc = subprocess.Popen(argv, stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
        os.close(slave)
        deadline = time.monotonic() + 30
        while not ready.exists():
            assert time.monotonic() < deadline and self.proc.poll() is None, "the child did not start"
            self._drain()
        self._drain()

    def _drain(self):
        import select

        while select.select([self.master], [], [], 0.05)[0]:
            if not os.read(self.master, 65536):
                return

    def close(self):
        os.close(self.master)
        self.master = None

    def wait(self):
        try:
            return self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pytest.fail("the app outlived its terminal")

    def kill(self):
        if self.master is not None:
            self.close()
        if self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait(timeout=10)


def _open(made: list, tmp_path, **kwargs) -> Terminal:
    made.append(Terminal(tmp_path, **kwargs))
    return made[-1]


@pytest.fixture
def terminal(tmp_path):
    made: list[Terminal] = []
    yield partial(_open, made, tmp_path)
    for term in made:
        term.kill()


def test_a_repeated_hangup_does_not_leave_the_app_running(terminal):
    term = terminal()
    term.proc.send_signal(signal.SIGHUP)
    time.sleep(0.005)  # a shell forwards the hangup it received, so a second one arrives mid-shutdown
    term.proc.send_signal(signal.SIGHUP)
    term.close()
    term.wait()  # the status is whatever flushing to a dead terminal gives
    assert term.quit_ran.exists()


def test_a_terminal_that_vanishes_without_a_signal_ends_the_app(terminal):
    term = terminal(controlling=False)
    term.close()
    term.wait()
    assert term.quit_ran.exists()


def test_a_quit_that_hangs_is_forced_out(terminal):
    term = terminal(stuck=True)
    term.proc.send_signal(signal.SIGTERM)
    assert term.wait() == 128 + signal.SIGTERM


def test_a_forced_exit_writes_what_the_stores_still_hold(monkeypatch):
    from src import main, store

    done = []
    monkeypatch.setattr(main, "_emergency_cleanup", lambda: done.append("children"))
    monkeypatch.setattr(store, "flush_all", lambda: done.append("stores"))
    main._final_cleanup()
    assert done == ["children", "stores"]
