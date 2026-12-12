#!/usr/bin/env python3
"""Static #89 record check (no Docker, no network).

Verifies internal consistency of the already-recorded stack-measured
evidence: corpus manifest hashes for the directory/API/EML fixtures,
the IMAP mail-rule JSON record (attachment hash == API checksum,
retained IMAP message hash pre == post), and the consumption-dir mount
in the Compose config. This does NOT re-run a live consume drill;
its summary line states that explicitly.
Exit 0 iff every static check passes.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEX64 = re.compile(r"^[0-9a-f]{64}$")

# Fixtures named in the prior stack-measured runs (PR #121 / #140).
EXPECTED = {
    "born_digital/smoke-born_digital-it-1.txt": (
        "cb772e7baad61e47251a0cee96913fbccb718c59776d8487cbc455555b1e9126"
    ),  # directory path, ingestion-evidence.md
    "born_digital/smoke-born_digital-en-1.txt": (
        "8d9d022d38ccb310f0f21360ea0c021e32060d108813482db2f5d0bfb3e5183a"
    ),  # API upload path, ingestion-evidence.md
    "email_eml/full-email_eml-it-01.eml": (
        "9c52ee41c142b2013c23ab52a9a57953c3b703dabe7a29118ac2630fff654db6"
    ),  # .eml sample, email-evidence.md (30/30 stored == host)
}


def manifest_hashes(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {d["path"]: d["sha256"] for d in data["documents"]}


def check_mail_record(rec):
    checks = [
        ("mail: attachment sha == API versions checksum",
         rec.get("attach_sha256") == rec.get("doc_checksums", {}).get(
             "api_versions_checksum")),
        ("mail: IMAP BODY.PEEK sha pre == post (retained byte-identical)",
         bool(rec.get("imap_pre_sha256"))
         and rec.get("imap_pre_sha256") == rec.get("imap_post_sha256")),
        ("mail: same UID before/after", rec.get("uid") == "1"
         and "UID 1" in rec.get("imap_post_flags", "")),
        ("mail: mark-read applied, not deleted/moved",
         "(\\Seen)" in rec.get("imap_post_flags", "")),
        ("mail: all recorded runtime checks pass",
         len(rec.get("checks", [])) == 17
         and all(c.get("pass") for c in rec["checks"])),
        ("mail: teardown exit 0, no leftover containers",
         rec.get("teardown_exit") == 0
         and rec.get("leftover_containers") == []),
    ]
    return checks


def main():
    results = []
    smoke = manifest_hashes(ROOT / "benchmarks/corpus/smoke.manifest.json")
    full = manifest_hashes(ROOT / "benchmarks/corpus/full.manifest.json")
    merged = {**smoke, **full}
    for path, want in EXPECTED.items():
        results.append((f"manifest hash matches prior run: {path}",
                        merged.get(path) == want))
    email = [p for p in full if p.startswith("email_eml/")]
    results.append(("manifest: 30 email_eml fixtures, all sha256 hex64",
                    len(email) == 30
                    and all(HEX64.match(full[p]) for p in email)))
    results.append(("manifest: all hashes hex64",
                    all(HEX64.match(h) for h in merged.values())))

    rec = json.loads((ROOT / "benchmarks/mail-rule-imap-evidence.json")
                     .read_text(encoding="utf-8"))
    results.extend(check_mail_record(rec))

    compose = (ROOT / "stacks/paperless/compose.yaml").read_text(
        encoding="utf-8")
    results.append(("config: per-deployment consume bind (STAB-FU #233)",
                    "PAPERLESS_CONSUME_DIR" in compose
                    and "COMPOSE_PROJECT_NAME" in compose
                    and ":/usr/src/paperless/consume" in compose))

    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    failed = [n for n, ok in results if not ok]
    print(f"static checks: {len(results) - len(failed)}/{len(results)} PASS")
    print("live consume drill on this branch: NOT VERIFIED "
          "(not run; relies on prior stack-measured PR #121/#140/#163 "
          "records checked above)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
