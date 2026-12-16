# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A broken HTTP exchange during `update-index` is handled like any other
network failure: fall back to the cached index, or report the error.

``http.client`` raises HTTPException for these, which is neither a URLError
nor an OSError, so they escaped as a traceback.
"""

import http.client
import io
import json
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from ebuild.cli.commands import cli
from ebuild.packages.index_sync import IndexSyncError, IndexSyncManager

URL = "https://example.com/index.json"
ERRORS = [http.client.IncompleteRead(b"[{", 900), http.client.BadStatusLine("garbage")]


class _Response(io.BytesIO):
    headers: dict = {}


class _Broken(_Response):
    def __init__(self, error):
        super().__init__()
        self.error = error

    def read(self, *args):
        raise self.error


@pytest.mark.parametrize("error", ERRORS, ids=lambda e: type(e).__name__)
def test_the_cached_index_is_used(tmp_path, error):
    manager = IndexSyncManager(index_dir=tmp_path)
    index = json.dumps([{"name": "demo", "version": "1"}]).encode()
    with patch("urllib.request.urlopen", return_value=_Response(index)):
        manager.sync(url=URL)

    with patch("urllib.request.urlopen", return_value=_Broken(error)):
        result = manager.sync(url=URL, force=True)

    assert result.is_fallback
    assert result.package_count == 1


@pytest.mark.parametrize("error", ERRORS, ids=lambda e: type(e).__name__)
def test_without_a_cache_it_is_an_index_sync_error(tmp_path, error):
    with patch("urllib.request.urlopen", return_value=_Broken(error)):
        with pytest.raises(IndexSyncError):
            IndexSyncManager(index_dir=tmp_path).sync(url=URL)


def test_a_url_that_cannot_be_requested_is_reported(tmp_path, monkeypatch):
    """No stub: http.client rejects the space before any connection."""
    monkeypatch.setenv("EBUILD_INDEX_PATH", str(tmp_path))
    monkeypatch.delenv("EBUILD_OFFLINE", raising=False)
    result = CliRunner().invoke(
        cli, ["update-index", "--url", "https://localhost/my index.json"]
    )
    assert isinstance(result.exception, SystemExit), repr(result.exception)
    assert result.exit_code == 1
    assert "Index update failed" in result.output
