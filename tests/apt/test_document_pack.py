"""Stage 5 (#248): versioned Document Pack contract.

Minimal declarative pack (document types, tags, custom fields,
classification/extraction/storage/workflow metadata) with
idempotent plan/apply/check against the Paperless API adapter.
Stub-Paperless only (synthetic, offline).
"""
import importlib.util
import json
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
APT = ROOT / "scripts" / "apt"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


pack_mod = load("document_pack", APT / "document_pack.py")

PACK = {
    "schema_version": 1,
    "pack_id": "personal-finance@1",
    "tenant_boundary_class": "personal",
    "compatibility": {"paperless": "3.5.1", "core": ">=0.1"},
    "document_types": [
        {"name": "Invoice", "match": "invoice", "custom_fields": ["invoice_number"]},
    ],
    "tags": ["finance", "invoice"],
    "custom_fields": [
        {"name": "invoice_number", "data_type": "string"},
    ],
    "classification_rules": [
        {"name": "invoice-rule", "document_type": "Invoice",
         "tags": ["invoice"], "match": "invoice"},
    ],
    "extraction_schemas": [
        {"name": "fatturapa", "document_type": "Invoice",
         "fields": ["numero", "data", "totale_documento"]},
    ],
    "storage_roles": {"originals": "archive", "source_drop": "source-drop"},
    "metadata_fields": {
        "invoice_number": {"owner": "finance-pack", "source": "fatturapa.numero"},
    },
    "workflows": [
        {"name": "human-verification", "steps": ["extract", "verify"]},
    ],
}


class StubPaperless:
    """In-memory tags/document_types/custom_fields with uniqueness,
    DRF-shaped validation, pagination (page_size=2), GET counting."""

    def __init__(self, fail_at_posts=()):
        self.lock = threading.Lock()
        self.state = {"tags": {}, "document_types": {}, "custom_fields": {}}
        self.fail_at_posts = set(fail_at_posts)
        self.posts = 0
        self.gets = 0
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, payload, status=200):
                body = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _ep(self):
                return urlparse(self.path).path.strip("/").split("/")[-1]

            def do_GET(self):
                from urllib.parse import parse_qs
                ep = self._ep()
                page = int(parse_qs(urlparse(self.path).query).get("page", ["1"])[0])
                with outer.lock:
                    outer.gets += 1
                    items = list(outer.state[ep].values())
                chunk = items[(page - 1) * 2:page * 2]
                nxt = f"/api/{ep}/?page={page + 1}" if page * 2 < len(items) else None
                self._send({"count": len(items), "next": nxt, "results": chunk})

            def do_POST(self):
                ep = self._ep()
                n = int(self.headers.get("Content-Length", "0") or 0)
                body = json.loads(self.rfile.read(n).decode() or "{}")
                with outer.lock:
                    outer.posts += 1
                    if outer.posts in outer.fail_at_posts:
                        self._send({"detail": "boom"}, status=500)
                        return
                    if ep == "custom_fields" and body.get("data_type") not in (
                            "string", "int", "float", "boolean", "date",
                            "money", "url", "file", "document_link"):
                        self._send({"data_type": ["invalid"]}, status=400)
                        return
                    if not body.get("name"):
                        self._send({"name": ["required"]}, status=400)
                        return
                    store = outer.state[ep]
                    if body.get("name") in store:
                        self._send({"name": ["already exists"]}, status=400)
                        return
                    nid = len(store) + 1
                    item = {"id": nid, **body}
                    store[body["name"]] = item
                self._send(item, status=201)

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def stop(self):
        self.srv.shutdown()

    def names(self, ep):
        with self.lock:
            return sorted(self.state[ep])


class DocumentPackTest(unittest.TestCase):
    def setUp(self):
        self.stub = StubPaperless()
        self.addCleanup(self.stub.stop)

    def test_plan_on_empty_is_all_create_and_posts_nothing(self):
        actions = pack_mod.plan_pack(PACK, self.stub)
        self.assertTrue(actions)
        self.assertTrue(all(a["action"] == "create" for a in actions))
        self.assertEqual(self.stub.posts, 0)

    def test_apply_then_reapply_is_idempotent_all_skip(self):
        first = pack_mod.apply_pack(self.stub.base, "tok", PACK,
                                    expected_tenant="personal")
        self.assertEqual(first["state"], "applied")
        self.assertEqual(self.stub.names("tags"), ["finance", "invoice"])
        self.assertEqual(self.stub.names("document_types"), ["Invoice"])
        self.assertEqual(self.stub.names("custom_fields"), ["invoice_number"])
        posts_after_first = self.stub.posts
        second = pack_mod.apply_pack(self.stub.base, "tok", PACK,
                                     expected_tenant="personal")
        self.assertEqual(second["state"], "applied")
        self.assertEqual(second["applied"], [])
        self.assertEqual(self.stub.posts, posts_after_first)

    def test_check_reports_drift_then_ok_after_apply(self):
        before = pack_mod.check_pack(self.stub.base, "tok", PACK,
                                     expected_tenant="personal")
        self.assertFalse(before["ok"])
        self.assertTrue(before["missing"])
        pack_mod.apply_pack(self.stub.base, "tok", PACK,
                            expected_tenant="personal")
        after = pack_mod.check_pack(self.stub.base, "tok", PACK,
                                    expected_tenant="personal")
        self.assertTrue(after["ok"])
        self.assertEqual(after["missing"], [])

    def test_partial_failure_reports_and_rerun_completes(self):
        self.stub.fail_at_posts = {3}  # mid-sequence: 2 applied, then fail
        first = pack_mod.apply_pack(self.stub.base, "tok", PACK,
                                    expected_tenant="personal")
        self.assertEqual(first["state"], "partial")
        self.assertEqual(len(first["applied"]), 2)
        self.assertEqual(first["failed"]["name"], "finance")
        second = pack_mod.apply_pack(self.stub.base, "tok", PACK,
                                     expected_tenant="personal")
        self.assertEqual(second["state"], "applied")
        self.assertEqual(self.stub.names("tags"), ["finance", "invoice"])

    def test_wrong_attribute_existing_is_drift_not_skip(self):
        self.stub.state["custom_fields"]["invoice_number"] = {
            "id": 1, "name": "invoice_number", "data_type": "int"}
        check = pack_mod.check_pack(self.stub.base, "tok", PACK,
                                    expected_tenant="personal")
        self.assertIn("custom_fields:invoice_number", check["drift"])
        self.assertFalse(check["ok"])
        result = pack_mod.apply_pack(self.stub.base, "tok", PACK,
                                     expected_tenant="personal")
        self.assertEqual(result["state"], "partial")
        self.assertEqual(result["failed"]["kind"], "custom_fields")

    def test_concurrent_apply_converges_to_single_objects(self):
        results = []

        def run():
            results.append(pack_mod.apply_pack(
                self.stub.base, "tok", PACK, expected_tenant="personal"))

        barrier = threading.Barrier(2)

        def run_barriered():
            barrier.wait(timeout=10)
            run()

        threads = [threading.Thread(target=run_barriered) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertTrue(all(r["state"] == "applied" for r in results))
        self.assertEqual(self.stub.names("tags"), ["finance", "invoice"])
        self.assertEqual(self.stub.names("document_types"), ["Invoice"])
        self.assertEqual(self.stub.names("custom_fields"), ["invoice_number"])
        self.assertTrue(pack_mod.check_pack(
            self.stub.base, "tok", PACK, expected_tenant="personal")["ok"])

    def test_cross_tenant_apply_refused_before_any_post(self):
        with self.assertRaises(ValueError):
            pack_mod.apply_pack(self.stub.base, "tok", PACK,
                                expected_tenant="institutional")
        self.assertEqual(self.stub.posts, 0)
        self.assertEqual(self.stub.gets, 0)

    def test_unsupported_schema_and_shape_refused(self):
        for mutate in (
                lambda p: p.update(schema_version=99),
                lambda p: p.update(bogus_key=True),
                lambda p: p["custom_fields"].append(
                    {"name": "x", "data_type": "nonsense"}),
                lambda p: p.update(tenant_boundary_class=""),
                lambda p: p["document_types"].append(
                    {"name": "Invoice"}),
                lambda p: p.update(tags=["invoice", "invoice"]),
                lambda p: p.update(tags="finance"),
                lambda p: p["custom_fields"].append({"data_type": "string"}),
                lambda p: p["classification_rules"].append(
                    {"name": "r2", "document_type": "Invoice",
                     "tags": ["undeclared"]}),
                lambda p: p["document_types"][0].update(
                    custom_fields=["undeclared_cf"]),
                lambda p: p["metadata_fields"].update(
                    {"undeclared_cf": {"owner": "x"}}),
                lambda p: p.update(compatibility={"paperless": "9.9"}),
                lambda p: (p.update(document_types=[], custom_fields=[],
                                    tags=[])),
                lambda p: p.pop("compatibility"),
                lambda p: p["document_types"][0].update(matching_algorithm=1),
                lambda p: p["document_types"][0].update(custom_fields="invoice_number"),
                lambda p: p.update(schema_version=True),
                lambda p: p.update(storage_roles=["originals"]),
        ):
            bad = json.loads(json.dumps(PACK))
            mutate(bad)
            with self.assertRaises(ValueError):
                pack_mod.validate_pack(bad)

    def test_plan_tenant_guard_and_multipage_state(self):
        with self.assertRaises(ValueError):
            pack_mod.plan_pack(PACK, self.stub, expected_tenant="institutional")
        # Objects beyond page 1 (stub page_size=2) must be found.
        pack_mod.apply_pack(self.stub.base, "tok", PACK,
                            expected_tenant="personal")
        with self.stub.lock:
            self.stub.state["tags"]["zzz-extra"] = {"id": 99, "name": "zzz-extra"}
            self.stub.state["tags"]["aaa-extra"] = {"id": 100, "name": "aaa-extra"}
        result = pack_mod.apply_pack(self.stub.base, "tok", PACK,
                                     expected_tenant="personal")
        self.assertEqual(result["state"], "applied")
        self.assertEqual(result["applied"], [])
        self.assertTrue(pack_mod.check_pack(
            self.stub.base, "tok", PACK, expected_tenant="personal")["ok"])

    def test_plan_against_existing_objects_is_skip(self):
        pack_mod.apply_pack(self.stub.base, "tok", PACK,
                            expected_tenant="personal")
        actions = pack_mod.plan_pack(PACK, self.stub)
        self.assertTrue(all(a["action"] == "skip" for a in actions))


if __name__ == "__main__":
    unittest.main()
