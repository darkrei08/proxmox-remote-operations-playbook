# Disposable embedder+pgvector deployment (#93 WF-13 test 5)

Template for two disposable synthetic deployments (A and B), each run as
its own Compose project with its own generated env file, pgvector volume,
Redis broker, network and secrets. Production config is untouched:
`stacks/paperless/` stays embedder-free and `benchmarks/isolation_live_check.py`
still guards that.

Run the live probes (each with its failing condition stated first, each
tearing its stacks down with `down -v` and verifying nothing remains):

```bash
python3 benchmarks/isolation_embedder_live.py test5
python3 benchmarks/isolation_embedder_live.py test6
python3 benchmarks/isolation_embedder_live.py test8
```

`embedder.py` is a deterministic hashing embedder service (OpenAI-compatible
`POST /v1/embeddings`, per-deployment Bearer key). It is not a neural
model; embedding quality is NOT VERIFIED here, boundary refusal is the
claim under test. Recorded results: `benchmarks/isolation-live-evidence-93.md`.
