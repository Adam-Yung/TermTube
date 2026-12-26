"""Validation behind the Settings rows: a refusal carries a one-line reason."""

import pytest

from src.config import Config
from src.tui.settings_fields import (
    FIELDS,
    SECTIONS,
    Refused,
    browser_status,
    parse_categories,
    parse_dir,
    parse_int,
    parse_template,
    parse_terminal,
)


def test_dir_accepts_an_existing_and_a_creatable_directory(tmp_path):
    assert parse_dir(f"  {tmp_path}  ") == str(tmp_path)
    assert parse_dir(str(tmp_path / "a" / "b")) == str(tmp_path / "a" / "b")


def test_dir_refuses_empty_relative_and_a_file(tmp_path):
    (tmp_path / "f").write_text("x", encoding="utf-8")
    for text, reason in (("", "Enter a directory"), ("rel/dir", "absolute"), (str(tmp_path / "f" / "x"), "is a file")):
        with pytest.raises(Refused, match=reason):
            parse_dir(text)


@pytest.mark.parametrize("text", ["", "../x.%(ext)s", "/abs/x.%(ext)s", "a/../x.%(ext)s", "C:\\x.%(ext)s"])
def test_template_reuses_the_download_guard(text):
    with pytest.raises(Refused, match="relative path without"):
        parse_template(text)


def test_template_accepts_subfolders():
    assert parse_template("%(uploader)s/%(title)s.%(ext)s") == "%(uploader)s/%(title)s.%(ext)s"


def test_int_range_and_text():
    parse = parse_int(10, 50)
    assert parse(" 20 ") == 20 and parse("10") == 10 and parse("50") == 50
    bad = (("9", "from 10 to 50"), ("51", "from 10 to 50"), ("x", "whole number"), ("2.5", "whole number"))
    for text, reason in bad:
        with pytest.raises(Refused, match=reason):
            parse(text)


def test_categories_are_checked_and_deduplicated():
    assert parse_categories("sponsor, intro  sponsor") == ["sponsor", "intro"]
    with pytest.raises(Refused, match="at least one"):
        parse_categories(" , ")
    with pytest.raises(Refused, match="Unknown: nope"):
        parse_categories("sponsor nope")


def test_browser_status_lines(tmp_path, monkeypatch):
    monkeypatch.setattr("src.browsers.detect_installed_browsers", lambda: [])
    config = Config(path=str(tmp_path / "c.yaml"))
    assert "no supported browser" in browser_status(config)
    config.set("browser", "none")
    assert "signed out" in browser_status(config)
    config.set("browser", "chrome")
    assert browser_status(config).startswith("chrome")


def test_every_field_belongs_to_a_section_and_shows_a_value(tmp_path):
    config = Config(path=str(tmp_path / "c.yaml"))
    assert {f.section for f in FIELDS} <= set(SECTIONS)
    for fld in FIELDS:
        if fld.kind not in ("action", "info"):
            assert fld.show(config) != "" or fld.key == "browser"
            config.reset(fld.key)


def test_terminal_path_must_be_an_existing_program(tmp_path):
    program = tmp_path / "st.exe"
    program.write_text("", encoding="utf-8")
    program.chmod(0o755)
    assert parse_terminal(f"  {program}  ") == str(program)
    for text in ("", "st", str(tmp_path / "missing")):
        with pytest.raises(Refused, match="full path"):
            parse_terminal(text)


def test_terminal_defaults_to_auto_and_ignores_a_non_string(tmp_path):
    config = Config(path=str(tmp_path / "config.yaml"))
    assert config.terminal == "auto"
    config.set("terminal", 7)
    assert config.terminal == "auto"
    config.set("terminal", " kitty ")
    assert config.terminal == "kitty"


def test_every_setting_explains_itself_and_is_found_by_name_and_key():
    for fld in FIELDS:
        assert fld.note or fld.kind == "info"
        assert fld.label.lower() in fld.searchable and fld.key in fld.searchable


def test_a_value_shows_short_and_is_compared_with_its_default(tmp_path):
    config = Config(path=str(tmp_path / "c.yaml"))
    assert not any(f.changed(config) for f in FIELDS)
    quality = next(f for f in FIELDS if f.key == "preferred_quality")
    config.set("preferred_quality", "1080")
    assert quality.show(config) == "1080p" and quality.show_default() == "best" and quality.changed(config)
    config.set("cache_ttl.home", 60)
    assert [f.key for f in FIELDS if f.changed(config)] == ["preferred_quality", "cache_ttl.home"]
    config.set("terminal", "/usr/bin/st")
    assert next(f for f in FIELDS if f.key == "terminal").show(config) == "/usr/bin/st"
