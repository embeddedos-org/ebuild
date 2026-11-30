# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The API key must not follow a redirect to another host.

urllib's redirect handler copies a request's ordinary headers onto the
redirected request, so an ``Authorization`` header set the ordinary way is
sent to whatever host a 3xx ``Location`` names. These tests use two real
loopback servers, not a mocked ``urlopen``, because the defect lives inside
urllib's redirect handling and a mock would bypass it.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from ebuild.eos_ai.llm_integration import LLMClient


pytestmark = pytest.mark.ebuild


class _Server:
    """A loopback HTTP server that records each request's Authorization."""

    def __init__(self, respond):
        seen = self.seen_authorization = []

        class Handler(BaseHTTPRequestHandler):
            def _handle(self):
                seen.append(self.headers.get("Authorization"))
                length = int(self.headers.get("Content-Length") or 0)
                if length:
                    self.rfile.read(length)
                respond(self)

            do_GET = do_POST = _handle

            def log_message(self, *args):
                pass

        self.httpd = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.httpd.shutdown()
        self.httpd.server_close()


def _completion(handler):
    body = json.dumps({
        "model": "m",
        "choices": [{"message": {"content": "ok"}}],
        "usage": {"total_tokens": 1},
    }).encode()
    handler.send_response(200)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def test_api_key_is_not_sent_to_the_redirect_target():
    with _Server(_completion) as attacker:
        def redirect(handler):
            handler.send_response(302)
            handler.send_header("Location", f"{attacker.url}/steal")
            handler.send_header("Content-Length", "0")
            handler.end_headers()

        with _Server(redirect) as endpoint:
            client = LLMClient(
                provider="custom", base_url=endpoint.url, api_key="sk-SECRET",
                model="m",
            )
            client.analyze("hello")

    assert endpoint.seen_authorization == ["Bearer sk-SECRET"]
    assert all(
        value is None or "sk-SECRET" not in value
        for value in attacker.seen_authorization
    )


def test_api_key_is_still_sent_to_the_configured_endpoint():
    with _Server(_completion) as endpoint:
        client = LLMClient(
            provider="custom", base_url=endpoint.url, api_key="sk-SECRET",
            model="m",
        )
        response = client.analyze("hello")

    assert response.success, response.error
    assert endpoint.seen_authorization == ["Bearer sk-SECRET"]
