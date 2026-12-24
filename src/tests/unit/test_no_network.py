"""The suite's own guard: no request leaves this machine, not even through a configured proxy."""

import urllib.error
import urllib.request

import pytest


def test_a_proxy_setting_does_not_open_a_way_out(monkeypatch):
    monkeypatch.setenv("https_proxy", "http://127.0.0.1:9")
    with pytest.raises(urllib.error.URLError, match="tests may not use the network"):
        urllib.request.urlopen("https://example.com", timeout=2)
