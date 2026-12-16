# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Something other than HTTP on Ollama's port means "not available".

``http.client`` reports a malformed reply with BadStatusLine, an
HTTPException, which urllib passes on and which is neither a URLError nor an
OSError. ``LLMClient.auto()`` raised it and ``ebuild analyze --llm`` failed,
although the LLM is optional.
"""

import socket
import threading

import pytest

from ebuild.eos_ai.llm_integration import LLMClient


@pytest.fixture
def non_http_url():
    server = socket.create_server(("127.0.0.1", 0))

    def serve() -> None:
        while True:
            try:
                conn, _ = server.accept()
            except OSError:
                return
            with conn:
                conn.recv(4096)
                conn.sendall(b"220 mail.example.com ESMTP\r\n")

    threading.Thread(target=serve, daemon=True).start()
    yield f"http://127.0.0.1:{server.getsockname()[1]}"
    server.close()


def test_non_http_service_is_not_available(non_http_url: str) -> None:
    assert LLMClient(provider="ollama", base_url=non_http_url).is_available() is False


def test_auto_detection_falls_through(monkeypatch, non_http_url: str) -> None:
    for name in ("OPENAI_API_KEY", "EOS_LLM_URL", "EOS_LLM_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("OLLAMA_HOST", non_http_url)
    assert LLMClient.auto().provider == "none"
