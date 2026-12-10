# Downstream consumption of versioned contracts and scaffolds

**Status:** Design proposal (WF-15, issue #78). Facts relied on are `PASS` in this worktree:
the parent repository is `darkrei08/proxmox-remote-operations-playbook` (not yet renamed, MIT,
`LICENSE` present); the ingestion schema lives at
`schemas/document-ingestion-manifest.v1.schema.json` (draft 2020-12,
`$id: urn:document-ingestion-contract:1`, `additionalProperties: false`,
`contract_version` pattern `^1\.[0-9]+\.[0-9]+$`); no git tags exist yet and there is no
`stacks/` directory (`stacks/paperless-ngx/` is "when built", ownership doc section 4).
Everything else is PROPOSED. Natural-key derivation is the single rule fixed by WF-07
(`boundary|system|external_id`, no component containing `|`), referenced here rather than
redefined.

## Central mechanism: vendored copy, pinned hash, provenance lockfile

One pattern for every text artifact: **a vendored copy plus a pinned SHA-256 in a committed
lockfile**, in the consumer repository. Consumers (`pi-second-brain-backend`,
`media-distillation-toolkit`, the future `apt-paperless-ngx`, the stack's own ingestor) never
build against a live upstream file.

```json
// contracts.lock.json (consumer root, committed)
{"artifacts": [{
  "name": "ingestion",
  "repo": "darkrei08/proxmox-remote-operations-playbook",
  "tag": "ingestion-contract/v1.1.0",
  "commit": "<40-hex>",
  "sha256": "<64-hex sha256 of the vendored schema file>",
  "vendored_path": "contracts/document-ingestion-manifest.v1.schema.json",
  "implemented_major": 1,
  "implemented_minor": 1,
  "fixtures": [
    {"path": "tests/fixtures/valid-scanned-bundle.json",
     "source": "docs/document-intelligence/schemas/examples/valid-scanned-bundle.json",
     "sha256": "<64-hex>", "expect": "valid"},
    {"path": "tests/fixtures/valid-video-source.json",
     "source": "docs/document-intelligence/schemas/examples/valid-video-source.json",
     "sha256": "<64-hex>", "expect": "valid"},
    {"path": "tests/fixtures/invalid-missing-hash.json",
     "source": "docs/document-intelligence/schemas/examples/invalid-missing-hash.json",
     "sha256": "<64-hex>", "expect": "invalid"},
    {"path": "tests/fixtures/invalid-unknown-major.json",
     "source": "docs/document-intelligence/schemas/examples/invalid-unknown-major.json",
     "sha256": "<64-hex>", "expect": "invalid"}
  ]
}]}
```

Fixtures have provenance too: each is copied from the parent's example at the same tag,
hash-pinned in the lockfile, and hash-checked by the same drift script. A fixture with no
lock entry is a drift failure, not an oversight.

## 1. Distribution table

| Artifact class | Mechanism (PROPOSED) | Version scheme (PROPOSED) | Consumer check |
|---|---|---|---|
| Ingestion JSON Schema | Vendored copy at `contracts/…v1.schema.json` with a `Source: <repo>@<tag> sha256:<…>` header comment is impossible in JSON, so provenance lives in the lockfile only; the MIT parent licence permits the copy and redistribution (PASS, `LICENSE`) | Per-contract tag `ingestion-contract/v<MAJOR>.<MINOR>.<PATCH>` (contract SemVer, independent of parent release tags) | Hash check against the lock (offline); valid/invalid fixtures validate (section 4) |
| Provenance schema (WF-07) | The same mechanism, reserved path `contracts/provenance-contract.v1.schema.json`. No schema file exists in the parent yet (`provenance_ref` is opaque in contract v1) - PASS | Independent tag `provenance-contract/v…`; `$id: urn:provenance-contract:1` mirrors the ingestion pattern | The same hash check once it lands; until then there is no lock entry and the check skips it by absence, stated in the lockfile comment |
| Compose scaffold `stacks/paperless-ngx` | One-time copy-out (template, not library): copying is the distribution act; the consumer then owns config (paths, roles, secrets in `.env`). No ongoing pull. A PROPOSED `UPSTREAM.md` in the copy records the source commit | Scaffold tag `paperless-stack/v0.x.y` on the parent; the consumer records the copied commit and diverges by design | Provenance record present; `docker compose config` parses. No hash pin: divergence is intended |
| └ Paperless image built from the scaffold (flobernd parser layer) | OCI image published from parent CI, pulled by digest | Immutable digest pin `paperless-custom@sha256:<…>`; rebuild per Paperless/plugin bump | `docker buildx imagetools inspect …@sha256:…`; deployments pin the digest, never `:latest` |
| Plugin configurations (paperless-ai/gpt env, workflow JSON, parser entrypoints) | Vendored config fragments with a `# Source: <repo>@<tag> sha256:<…>` header; secrets only as `.example` keys, never values (PROPOSED) | The lock entry pins both the upstream plugin tag (for example paperless-ai `v4.9.3`, PASS per the plugin matrix) and the fragment hash | Hash check, plus asserting the single-writer flags (paperless-gpt write steps off outside its DocumentLink partition, per the matrix) |
| Benchmark eval set | Release tarball `benchmark-eval/vX.Y.Z.tar.gz` plus `SHA256SUMS` as parent release assets; the consumer commits only a manifest (per-file sha256 plus expected verdicts) and a small golden subset | Dataset SemVer; fixtures are immutable per version - a fix means a new version, never an in-place edit | Manifest hashes against the extracted tarball in the benchmark job only; normal CI checks the manifest and golden subset offline |

Rejected per class: scaffold-as-submodule or tarball-pull loses because deployments must
diverge immediately (roles, paths, secrets) - a pulled-and-pinned scaffold fights its only
legitimate use. A fully vendored eval set loses because it bloats every consumer's history
with blobs only benchmark runs need.

## 2. Schema options weighed

Constraint (given): a consumer with no network beyond GitHub must still build, and editing a
shared artifact in place is forbidden.

| Option | Verdict | Why it loses / wins |
|---|---|---|
| Git submodule of the parent | REJECT | A fresh clone still needs network to initialise the submodule (fails offline and partial clones); it pins the whole parent repository to consume one file; the pin is a commit SHA, so reviewers see no readable diff of what changed; recursive CI checkout cost per consumer |
| Vendored copy + pinned sha256 in a lockfile | **CHOSEN** | Builds fully offline; updates arrive as ordinary reviewable diffs; the hash makes in-place edits detectable; one JSON file, no toolchain; the MIT licence permits the copy (PASS) |
| Fetched at CI from a raw file by tag | REJECT as a build input; KEEP as the update probe (section 5) | Breaks the offline build; a tag is mutable, so a moved tag turns into a red build instead of a reviewed update; a raw URL is not a release artifact with notes or a changelog |
| Published package (npm/PyPI/OCI/GitHub Packages) | REJECT | A new registry, namespace and release pipeline for one JSON file; npm/PyPI also violate "no network beyond GitHub"; package versioning conflates with contract versioning; per-language packaging (backend JS versus toolkit Python) duplicates the same schema |

## 3. Compatibility policy (aligned with WF-04)

- Declaration location (PROPOSED): `contracts.lock.json` `implemented_major`/`implemented_minor`
  plus a `SUPPORTED_CONTRACT_MAJOR` constant in consumer code; CI asserts lock == constant ==
  schema `$id` major (extracted by regex, section 4). The runtime negotiation key remains the
  manifest's own `contract_version` (PASS, WF-04).
- WF-04 rules carried over unchanged (PASS): minor = add an optional field or enum value;
  producers must not emit features above the negotiated minor; because v1 is
  `additionalProperties: false`, a minor addition is safe only for lenient consumers, else it
  is major; within-major validity is forever; hash-`basis` semantics and the same-hash no-op
  invariant changing is a major.
- Deprecation window (PROPOSED, applies only across majors): when `2.0.0` ships, `1.x` is
  deprecated. Producers may emit either major for 12 months or 2 further minors of `2.x`,
  whichever is longer; `1.x` patch fixes continue for 6 months into that window; afterwards
  consumers reject `1.x` explicitly. No silent coercion at any point.
- A major bump requires of each consumer (PROPOSED checklist): vendor the new-major schema
  under a new path (v1 and v2 schemas coexist during the window:
  `…v1.schema.json`, `…v2.schema.json`); bump `implemented_major`; migrate fixtures (with
  their lock entries); state accept-old/accept-new/reject-old explicitly in code; re-run the
  drift check (section 4). Natural-key derivation is prose in v1 (WF-04 leaves the pattern
  question to WF-15): do **not** regex-enforce it in-schema, because `external_id` values may
  contain `/` (the WF-07 rule joins on `|`, which components must not contain); enforce the
  derivation, including the delimiter rule, in producer tests instead.

## 4. Drift detection (offline CI, exact commands)

The consumer commits two files: `scripts/check-contracts.sh` and
`scripts/validate-contract.py`. The validator is a **stdlib-only subset validator** covering
exactly the keywords the vendored schema uses (`type`, `required`, `properties`,
`additionalProperties`, `enum`, `const`, `pattern`, `minLength`/`maxLength`, `minimum`,
`allOf` with `if`/`then`). This is deliberate: `python3 -m jsonschema` fails on a clean host
with `No module named jsonschema` (observed in the WF-04 verification on this machine), so a
CI step that depends on it is not runnable offline. The subset validator is vendored
*pinned by the same lockfile mechanism if it originates upstream*; in its first use it is a
consumer-local file whose behaviour is covered by the fixture verdicts below. If the schema
ever grows a keyword the subset does not implement, the validator must fail loudly
(`unsupported keyword`) rather than silently pass.

```bash
#!/usr/bin/env bash
# Offline contract drift check. No network. Exit 1 with an ERROR line on any drift.
set -u
fail=0
err() { echo "ERROR: contract drift: $*"; fail=1; }

# 1. Lockfile parses and declares the ingestion artifact at major 1.
jq -e '.artifacts[] | select(.name=="ingestion" and .implemented_major==1)' \
  contracts.lock.json >/dev/null 2>&1 \
  || err "contracts.lock.json missing ingestion artifact at implemented_major=1"

# 2. Vendored schema and every fixture match their pinned sha256.
jq -r '.artifacts[] | select(.name=="ingestion") | "\(.sha256)  \(.vendored_path)", (.fixtures[] | "\(.sha256)  \(.path)")' \
  contracts.lock.json | sha256sum -c - >/dev/null 2>&1 \
  || err "vendored schema or fixture hash mismatch vs contracts.lock.json; restore the file or update lockfile+code together"

# 3. $id major, lock major and contract_version pattern major agree, and fixtures verdict correctly.
python3 scripts/validate-contract.py contracts.lock.json || err "schema/fixture validation failed (see output above)"

if [ "$fail" -ne 0 ]; then
  echo "FAIL: contract drift detected; restore file(s) or update lockfile+code together"
  exit 1
fi
echo "PASS: contracts in sync"
```

`scripts/validate-contract.py` (stdlib only) behaviour, which the script above relies on: it
reads the lockfile, extracts the schema `$id` major with the regex `:([0-9]+)$` and compares
it **as an integer** to `implemented_major` (a suffix test such as `endswith(":1")` would
false-positive on major 10, so it is not used); it checks that the `contract_version` pattern
accepts `<major>.0.0`; then it validates every fixture in the lockfile against the vendored
schema with the subset validator and compares the verdict to the fixture's `expect` value.
Every failure prints a specific line (`major mismatch: lock=1 schema=2`,
`fixture valid-video-source.json: expected valid, got invalid: …`) and exits non-zero, so the
`ERROR:` line from the shell script is always preceded by the concrete cause. On success it
prints exactly:

```
PASS: ingestion @<tag> major=<M> minor=<m>; 4 fixtures verdict as expected
```

Failure output a maintainer sees for the common case (vendored file edited, lock not
updated), in order:

```
ERROR: contract drift: vendored schema or fixture hash mismatch vs contracts.lock.json; restore the file or update lockfile+code together
FAIL: contract drift detected; restore file(s) or update lockfile+code together
```

Worked example A - minor `1.0.0 -> 1.1.0` (PROPOSED scenario: an optional `source.language`
is added):

1. The parent tags `ingestion-contract/v1.1.0`; `$id` stays `:1` and the pattern stays
   `^1\.`.
2. The scheduled probe (section 5) opens a consumer PR updating the vendored file, the lock
   `tag`/`commit`/`sha256`, `implemented_minor` 0 -> 1, and adds a fixture exercising the new
   field, with its own lock entry.
3. CI: hash passes; the old `1.0.0` fixtures still validate; the new fixture validates.
4. Gate: until that PR merges, consumers declare `1.0` and producers must not emit
   `source.language` to them (strict `additionalProperties: false` would reject it - a PASS
   consequence of WF-04).
5. After merge, producers may emit the field to upgraded consumers.

Worked example B - major `2.0.0` refused: the v2 schema arrives as `…v2.schema.json` with
`$id:…:2`. If it is vendored without a code change, step 3 fails and the maintainer sees:

```
major mismatch: lock implemented_major=1, schema $id major=2
ERROR: contract drift: schema/fixture validation failed (see output above)
FAIL: contract drift detected; restore file(s) or update lockfile+code together
```

At runtime, a manifest with `contract_version: "2.0.0"` fails the v1 pattern and is
rejected/quarantined, never coerced (PASS, WF-04 `invalid-unknown-major.json`).

## 5. Update discovery without a central registry

The lockfile is the consumer's registry-of-one; discovery is polling GitHub, the only network
allowed (PROPOSED):

- Releases watch: watch `darkrei08/proxmox-remote-operations-playbook` releases on GitHub;
  each contract release carries notes and a `CHANGELOG` entry per artifact prefix (required
  by this policy, since no tags exist yet - PASS).
- Scheduled probe (a weekly consumer CI cron, the sole online contract step), finished with
  `--paginate` so tags beyond the first page are not silently missed:

  ```bash
  gh api --paginate "repos/darkrei08/proxmox-remote-operations-playbook/tags?per_page=100" \
    --jq '.[].name' | grep '^ingestion-contract/v'
  ```

  compared with the lockfile `tag` (the same pattern per artifact prefix; scaffold, image and
  eval tags are ignored by prefix). On a newer tag it opens a bump PR containing the diff
  against `gh api …/contents/<path>?ref=<tag>` plus the new sha256, or fails the scheduled
  job with a `::notice::` if PR automation is disabled. GitHub state is read through the
  authenticated `gh` CLI, never an anonymous fetch.
- Human path: `gh release list --repo darkrei08/proxmox-remote-operations-playbook` filtered
  by the artifact's tag prefix.

## NOT VERIFIED / NOT RUN

No consumer CI, vendored schema, lockfile, validator, probe or bump PR exists yet in any
consumer repository; `stacks/`, the WF-07 schema file, and all contract tags are future work
being created by this map's later tickets. The subset validator's keyword coverage is exactly
the v1 schema's keyword set as of `643a828`; a schema change adding a keyword without
updating the validator fails loudly by design (section 4), which is NOT RUN against a real
consumer today.
