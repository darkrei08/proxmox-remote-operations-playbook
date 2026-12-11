#!/usr/bin/env python3
"""Disposable embedder service for WF-13 test 5 (#93, live addendum).

Deterministic hashing embedder (signed bag-of-hashed-tokens, L2-normalised)
behind an OpenAI-compatible POST /v1/embeddings shape, authenticated with a
per-deployment Bearer key from EMBED_API_KEY. This is a real HTTP service
with a real vector output; it is NOT a neural model, so embedding quality
is out of scope - the boundary behaviour (who may embed/query, which rows
a query can return) is what this stack exists to prove.

Stdlib only. No network egress, no persistence, no logging of inputs/keys.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKEN_RE = re.compile(r"[a-z0-9]+")


def embed_texts(texts, model="hashing-live93-v1", dim=32):
    if not isinstance(texts, list) or not texts:
        raise ValueError("inputs must be a non-empty list")
    if not isinstance(dim, int) or dim < 1:
        raise ValueError("dim must be a positive integer")
    out = []
    for text in texts:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("each input must be non-empty text")
        vec = [0.0] * dim
        for token in TOKEN_RE.findall(text.lower()):
            h = int.from_bytes(hashlib.sha256(token.encode()).digest()[:8], "big")
            sign = 1.0 if (h >> 16) & 1 else -1.0
            vec[h % dim] += sign
        norm = sum(x * x for x in vec) ** 0.5
        if norm > 0:
            vec = [x / norm for x in vec]
        out.append(vec)
    return out


def make_handler(api_key, model, dim):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # keep inputs/keys out of logs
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
                self._send(200, {"ok": True, "model": model, "dim": dim})
            else:
                self._send(404, {"error": {"message": "not found"}})

        def do_POST(self):
            if self.path != "/v1/embeddings":
                self._send(404, {"error": {"message": "not found"}})
                return
            if self.headers.get("authorization") != f"Bearer {api_key}":
                self._send(401, {"error": {"message": "unauthorized"}})
                return
            try:
                length = int(self.headers.get("content-length") or 0)
                body = json.loads(self.rfile.read(length) or b"{}")
                inputs = body.get("input")
                if isinstance(inputs, str):
                    inputs = [inputs]
                vectors = embed_texts(inputs, model=model, dim=dim)
            except Exception:
                self._send(400, {"error": {"message": "invalid_request"}})
                return
            self._send(200, {
                "object": "list",
                "model": body.get("model") or model,
                "data": [
                    {"object": "embedding", "index": i, "embedding": v}
                    for i, v in enumerate(vectors)
                ],
            })

    return Handler


def main():
    api_key = os.environ.get("EMBED_API_KEY", "")
    if not api_key:
        raise SystemExit("EMBED_API_KEY is required")
    model = os.environ.get("EMBED_MODEL", "hashing-live93-v1")
    dim = int(os.environ.get("EMBED_DIM", "32"))
    port = int(os.environ.get("EMBED_PORT_INTERNAL", "8080"))
    server = ThreadingHTTPServer(("0.0.0.0", port), make_handler(api_key, model, dim))
    server.serve_forever()


if __name__ == "__main__":
    main()
