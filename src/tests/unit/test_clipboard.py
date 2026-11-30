"""Copying must return even though a Linux clipboard program stays behind to hold the selection.

The "clipboard program" here is a shell script; the real clipboard is never touched.
"""

import sys
import time

import pytest

from src import plat

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="the fake clipboard program is a shell script")


def _use(monkeypatch, script):
    monkeypatch.setattr(plat, "_clipboard_commands", lambda: [["sh", "-c", script]])


def test_a_program_that_keeps_running_to_own_the_selection_does_not_block(monkeypatch, tmp_path):
    copied = tmp_path / "copied"
    # What xclip does: take the text, then stay in the background with the same stdout and stderr.
    _use(monkeypatch, f"cat > '{copied}'; sleep 8 &")
    started = time.monotonic()
    assert plat.clipboard_copy("https://example.com/x") is True
    assert time.monotonic() - started < 4
    assert copied.read_text(encoding="utf-8") == "https://example.com/x"


def test_a_program_that_never_exits_is_given_up_on(monkeypatch):
    _use(monkeypatch, "exec sleep 30")
    monkeypatch.setattr(plat, "_CLIPBOARD_TIMEOUT_S", 0.5)
    assert plat.clipboard_copy("x") is False


def test_a_failing_program_reports_failure(monkeypatch):
    _use(monkeypatch, "exit 1")
    assert plat.clipboard_copy("x") is False
