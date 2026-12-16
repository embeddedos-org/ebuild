# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""OLLAMA_HOST without a port means Ollama's port, not port 80.

Ollama accepts ``OLLAMA_HOST=gpu-box`` and listens on 11434. The client turned
it into ``http://gpu-box``, probed port 80 and reported that no LLM provider
was available.
"""

import pytest

from ebuild.eos_ai.llm_integration import LLMClient


@pytest.mark.parametrize(
    "host, url",
    [
        ("gpu-box", "http://gpu-box:11434"),
        ("192.168.1.20", "http://192.168.1.20:11434"),
        ("[::1]", "http://[::1]:11434"),
        (" gpu-box/ollama ", "http://gpu-box:11434/ollama"),
        # A port or a scheme that is given is respected.
        ("gpu-box:8080", "http://gpu-box:8080"),
        ("0.0.0.0:11434", "http://0.0.0.0:11434"),
        ("http://gpu-box", "http://gpu-box"),
        ("https://llm.example.com", "https://llm.example.com"),
    ],
)
def test_ollama_host_default_port(monkeypatch, host: str, url: str) -> None:
    monkeypatch.setenv("OLLAMA_HOST", host)
    assert LLMClient(provider="ollama").base_url == url
