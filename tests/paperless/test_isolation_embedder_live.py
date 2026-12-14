"""Static/offline tests for the #93 live embedder deployment (WF-13 test 5).

No network, no containers: guards the disposable embedder+pgvector stack
shape, the deterministic embedder function, the live runner's stated
failing conditions, and the evidence table. Live behaviour itself is run
by benchmarks/isolation_embedder_live.py and recorded in
benchmarks/isolation-live-evidence-93.md; this file never upgrades it.
"""

import importlib.util
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
STACK = REPO / "stacks" / "paperless-embedder-live93"
EVIDENCE = REPO / "benchmarks" / "isolation-live-evidence-93.md"
RUNNER = REPO / "benchmarks" / "isolation_embedder_live.py"


def load_embedder():
    spec = importlib.util.spec_from_file_location(
        "iso93_embedder", STACK / "embedder.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestEmbedderStackShape(unittest.TestCase):
    def test_compose_has_pgvector_embedder_broker_no_hardcoded_secrets(self):
        compose = (STACK / "compose.yaml").read_text(encoding="utf-8")
        for svc in ("pgvector:", "embedder:", "broker:"):
            self.assertIn(svc, compose)
        self.assertIn("pgvector/pgvector:pg17@sha256:", compose)
        active = "\n".join(l for l in compose.splitlines()
                           if not l.lstrip().startswith("#"))
        # Secrets only via env placeholders, never literal values.
        self.assertNotRegex(active, r"POSTGRES_PASSWORD:\s+(?!\$\{)\S+")
        self.assertNotRegex(active, r"EMBED_API_KEY:\s+(?!\$\{)\S+")
        self.assertIn("${POSTGRES_PASSWORD:?", active)
        self.assertIn("${EMBED_API_KEY:?", active)
        # Loopback-only published ports, parameterised per deployment.
        self.assertIn("127.0.0.1:${PG_PORT", active)
        self.assertIn("127.0.0.1:${EMBED_PORT", active)

    def test_init_sql_creates_vector_schema_with_owner_predicate(self):
        sql = (STACK / "init.sql").read_text(encoding="utf-8")
        self.assertIn("CREATE EXTENSION IF NOT EXISTS vector", sql)
        for table in ("documents", "segments", "segment_embeddings"):
            self.assertIn(f"CREATE TABLE IF NOT EXISTS {table}", sql)
        self.assertIn("owner_id", sql)

    def test_native_paperless_stack_still_has_no_embedder(self):
        paperless = REPO / "stacks" / "paperless"
        text = "\n".join(p.read_text(encoding="utf-8")
                         for p in sorted(paperless.glob("compose*.yaml")))
        active = "\n".join(l for l in text.splitlines()
                           if not l.lstrip().startswith("#")).lower()
        self.assertNotIn("pgvector", active)
        self.assertNotIn("embedder:", active)


class TestEmbedderFunction(unittest.TestCase):
    def test_deterministic_normalised_vectors(self):
        mod = load_embedder()
        a = mod.embed_texts(["identical synthetic needle body"], model="m", dim=32)
        b = mod.embed_texts(["identical synthetic needle body"], model="m", dim=32)
        self.assertEqual(a, b)
        self.assertEqual(len(a[0]), 32)
        norm = sum(x * x for x in a[0]) ** 0.5
        self.assertAlmostEqual(norm, 1.0, places=6)

    def test_different_text_different_vector(self):
        mod = load_embedder()
        a = mod.embed_texts(["alpha synthetic body"], model="m", dim=32)[0]
        b = mod.embed_texts(["beta synthetic body"], model="m", dim=32)[0]
        self.assertNotEqual(a, b)


class TestRunnerAndEvidence(unittest.TestCase):
    def test_runner_states_failing_conditions_before_probes(self):
        runner = RUNNER.read_text(encoding="utf-8")
        for marker in (
            "FAILING_CONDITION test5",
            "FAILING_CONDITION test6",
            "FAILING_CONDITION test8",
            "PASS-refused",
            "FAIL-observed",
            "NOT VERIFIED",
        ):
            self.assertIn(marker, runner)

    def test_evidence_has_embedder_addendum_and_nine_test_table(self):
        evidence = EVIDENCE.read_text(encoding="utf-8")
        self.assertIn("Embedder live addendum", evidence)
        for row in range(1, 10):
            self.assertIsNotNone(
                re.search(rf"^\| {row} \|", evidence, re.MULTILINE),
                f"nine-test table row {row} missing")
        # Honest limits retained: native importer + generic egress stand.
        self.assertIn("FAIL-observed", evidence)
        self.assertIn("all-nine-refused", evidence.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
