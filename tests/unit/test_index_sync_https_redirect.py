# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The HTTPS-only rule for the package index covers every redirect.

sync() refuses an http:// URL, but urlopen() follows a redirect from https://
to http://, and the index that arrived that way was cached as usual.

Only the connection is replaced here (``https_open``/``http_open``), so each
test goes through urllib's own redirect handling without using the network.
"""

import io
import json
import urllib.request
from email.message import Message
from urllib.response import addinfourl

import pytest

from ebuild.packages.index_sync import IndexSyncError, IndexSyncManager

URL = "https://example.com/index.json"
INDEX = json.dumps([{
    "name": "demo", "version": "1", "url": "https://example.com/d.tar.gz",
    "checksum": "a" * 64,
}]).encode()


@pytest.fixture
def serve(monkeypatch):
    """serve({url: redirect target}) -> list of the URLs requested.

    A URL that is not a key returns the index.
    """
    redirects, requested = {}, []

    def respond(self, request):
        requested.append(request.full_url)
        target = redirects.get(request.full_url)
        headers = Message()
        if target:
            headers["Location"] = target
        response = addinfourl(
            io.BytesIO(b"" if target else INDEX), headers, request.full_url,
            302 if target else 200,
        )
        response.msg = "Found" if target else "OK"
        return response

    monkeypatch.setattr(urllib.request.HTTPSHandler, "https_open", respond)
    monkeypatch.setattr(urllib.request.HTTPHandler, "http_open", respond)
    monkeypatch.delenv("EBUILD_OFFLINE", raising=False)

    def configure(mapping):
        redirects.update(mapping)
        return requested

    return configure


def _assert_refused(tmp_path):
    manager = IndexSyncManager(index_dir=tmp_path)
    with pytest.raises(IndexSyncError, match="redirects to insecure"):
        manager.sync(url=URL)
    assert not manager.packages_json.exists()
    assert list(manager.recipes_dir.iterdir()) == []


def test_a_redirect_to_http_is_not_followed(tmp_path, serve):
    requested = serve({URL: "http://mirror.example.com/index.json"})
    _assert_refused(tmp_path)
    assert requested == [URL]


def test_a_chain_through_http_that_ends_at_https_is_refused(tmp_path, serve):
    """Whoever alters the http:// reply chooses the https:// address after it."""
    requested = serve({
        URL: "http://mirror.example.com/index.json",
        "http://mirror.example.com/index.json": "https://evil.example.com/index.json",
    })
    _assert_refused(tmp_path)
    assert requested == [URL]


def test_a_later_hop_is_checked_too(tmp_path, serve):
    second = "https://mirror.example.com/index.json"
    requested = serve({URL: second, second: "http://mirror.example.com/index.json"})
    _assert_refused(tmp_path)
    assert requested == [URL, second]


@pytest.mark.parametrize("location, target", [
    ("https://mirror.example.com/index.json", "https://mirror.example.com/index.json"),
    ("/v2/index.json", "https://example.com/v2/index.json"),
])
def test_https_redirects_are_followed(tmp_path, serve, location, target):
    requested = serve({URL: location})
    assert IndexSyncManager(index_dir=tmp_path).sync(url=URL).package_count == 1
    assert requested == [URL, target]


def test_the_opener_in_use_before_is_restored(tmp_path, serve):
    """Other users of urlopen(), such as the LLM client, may use http://."""
    serve({URL: "http://mirror.example.com/index.json"})
    mine = urllib.request.build_opener()
    before = urllib.request._opener
    urllib.request.install_opener(mine)
    try:
        _assert_refused(tmp_path)
        assert urllib.request._opener is mine
    finally:
        urllib.request.install_opener(before)
