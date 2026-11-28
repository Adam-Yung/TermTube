"""A UI that stops ticking leaves its threads' stacks in a file; one that keeps ticking leaves nothing."""

import time

from src import logger, stall_dump


def test_a_stall_writes_the_stacks(tmp_path):
    with (tmp_path / "dump").open("w+", encoding="utf-8") as file:
        stall_dump.arm(file, after=0.05)
        time.sleep(0.4)
        file.seek(0)
        written = file.read()
        stall_dump.disarm(file)
    assert "test_a_stall_writes_the_stacks" in written


def test_ticking_keeps_the_file_empty(tmp_path):
    with (tmp_path / "dump").open("w+", encoding="utf-8") as file:
        for _ in range(10):
            stall_dump.arm(file, after=0.5)
            time.sleep(0.02)
        stall_dump.disarm(file)
    assert (tmp_path / "dump").read_text(encoding="utf-8") == ""


def test_only_a_debug_run_has_a_dump_file(tmp_path, monkeypatch):
    monkeypatch.setattr(logger, "is_debug", lambda: False)
    assert stall_dump.open_dump_file() is None
    monkeypatch.setattr(logger, "is_debug", lambda: True)
    monkeypatch.setattr(logger, "log_file", lambda: tmp_path / "run.log")
    with stall_dump.open_dump_file() as file:
        assert file.name == str(tmp_path / "run-stall.log")
