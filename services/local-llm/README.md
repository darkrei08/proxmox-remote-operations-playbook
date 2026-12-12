# Local LLM stub (Paperless APT pipeline)

Stdlib-only OpenAI-compatible `POST /v1/chat/completions` (extractive
stub, no weights) mirroring the #93 embedder boundary shape: Bearer
key from `LOCAL_LLM_API_KEY`, `GET /healthz`, no persistence, no input
logging. It exists so the organizer wiring is provable offline; it is
NOT a generative model and must never be presented as one. Replace the
handler body with llama.cpp (primary per WF-06) behind the same
endpoint when weights are separately authorized; organizer and tests
stay unchanged.

Run: `LOCAL_LLM_API_KEY=... python3 generate.py` (port from
`LOCAL_LLM_PORT`, default 11434). In Compose it joins only the
`backend` network of `compose.offline-usable.yaml` via
`stacks/paperless/compose.apt-pipeline.yaml`.
