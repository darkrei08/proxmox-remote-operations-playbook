#!/usr/bin/env python3
"""Local generation stub (Paperless APT pipeline).

OpenAI-compatible POST /v1/chat/completions over stdlib HTTP, like the
#93 embedder shape, but for generation. This is deliberately NOT a
neural model: it is an extractive stub (first sentences / keyword
title) so the Paperless-side wiring (auth key, request/response shape,
timeout, no-egress) can be proven without weights. Swap the handler
body for llama.cpp/vLLM behind the same endpoint; the organizer and
tests must not change.

Auth: Bearer LOCAL_LLM_API_KEY from env (never logged). GET /healthz
is unauthenticated. No persistence, no input logging, prompt size capped.
"""
from __future__ import annotations

import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MODEL = "local-stub-extractive-v1"
MAX_PROMPT_CHARS = 20000


def stub_generate(messages):
    """Extractive summary: last user text -> first 3 sentences, capped."""
    user = ""
    for m in messages or []:
        if isinstance(m, dict) and m.get("role") == "user" and isinstance(m.get("content"), str):
            user = m["content"]
    text = " ".join(user.split())[:MAX_PROMPT_CHARS]
    sentences = re.split(r"(?<=[.!?])\s+", text)
    picked = " ".join(s for s in sentences[:3] if s.strip()).strip()
    if not picked:
        picked = text[:280]
    return picked or "(empty prompt)"


def make_handler(api_key):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, status, payload):
            body = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/healthz":
                self._send(200, {"ok": True, "model": MODEL, "stub": True})
            else:
                self._send(404, {"error": {"message": "not found"}})

        def do_POST(self):
            if self.path != "/v1/chat/completions":
                self._send(404, {"error": {"message": "not found"}})
                return
            auth = self.headers.get("Authorization", "")
            if not api_key or auth != f"Bearer {api_key}":
                self._send(401, {"error": {"message": "unauthorized"}})
                return
            try:
                n = int(self.headers.get("Content-Length", "0"))
                req = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
            except Exception:
                self._send(400, {"error": {"message": "bad json"}})
                return
            messages = req.get("messages") or []
            text = stub_generate(messages)
            self._send(200, {
                "id": "chatcmpl-local-stub",
                "object": "chat.completion",
                "model": MODEL,
                "choices": [{
                    "index": 0,
                    "message": {"role": "assistant", "content": text},
                    "finish_reason": "stop",
                }],
                "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            })

    return Handler


def main():
    port = int(os.environ.get("LOCAL_LLM_PORT", "11434"))
    key = os.environ.get("LOCAL_LLM_API_KEY", "")
    server = ThreadingHTTPServer(("0.0.0.0", port), make_handler(key))
    server.serve_forever()


if __name__ == "__main__":
    main()
