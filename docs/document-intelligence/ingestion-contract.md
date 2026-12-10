# Document ingestion contract (v1)

**Status:** Decided as a design proposal (WF-04, issue #67). **Evidence:** schema and
examples validated locally (see Verification); Paperless facts are static at v3.5.1 from the
[capability baseline](paperless-capability-baseline.md). **NOT RUN:** no Paperless instance,
consumer or ingestor was executed. Hashes in the examples are synthetic.

Schema: [`schemas/document-ingestion-manifest.v1.schema.json`](schemas/document-ingestion-manifest.v1.schema.json)
(draft 2020-12, `$id: urn:document-ingestion-contract:1`).
Examples: [`schemas/examples/`](schemas/examples/) - two valid, two invalid.

## Fields

| Field | Type | Required | Meaning / justification |
|---|---|---|---|
| `contract_version` | string, `1.x.y` | yes | Negotiation and evolution key; the major is closed in the v1 schema |
| `tenant_boundary_class` | enum `personal, household, professional, institutional, public` | yes | Isolation class only; never a tenant or institution name: the generic parent holds no institutional identifiers (WF-01) |
| `source_kind` | enum `document, email, xml, signed_container, audio, video, image` | yes | One contract for documents and media; the kind drives the downstream parser, not the shape |
| `source.system` | string | yes | Originating system role or id (mail account, scanner drop); disambiguates ids |
| `source.external_id` | string | yes | Stable id in that system (mail Message-ID plus part, object id, barcode ASN); part of the natural key |
| `source.original_filename` | string | yes | Name as received, before any DMS rename; evidence, not a path |
| `source.mime_type` | string (media type) | yes | Parser routing and mismatch detection against the bytes |
| `source.size_bytes` | integer >= 0 | yes | Cheap integrity and truncation check before hashing |
| `content_hash.algorithm` | enum `sha256` | yes | Closed in v1; matches the backend SHA-256 identity and the Paperless checksum family |
| `content_hash.value` | string, 64 hex | yes | Digest of the `basis` bytes; primary byte identity when the basis is `original_file` |
| `content_hash.basis` | enum `original_file, normalised_text, archived_pdfa` | yes | Which bytes were hashed. Prevents silent identity drift: an OCR re-run yields a new normalised-text hash for the same paper, and an archive PDF/A hash must never be compared with an original-file hash |
| `storage_roles.source_drop` | string role | yes | Read-only landing role, resolved by deployment config; never a host path |
| `storage_roles.archive_destination` | string role | yes | Preservation destination role (for example the Paperless archive file) |
| `storage_roles.export_destination` | string role | yes | Export/bundle destination role. Roles travel between profiles; paths do not |
| `idempotency.natural_key` | string | yes | Logical-document key: `tenant_boundary_class + "|" + source.system + "|" + source.external_id`, derived once by the producer. This `|`-joined form is the single derivation rule for map #63, fixed by WF-07: no component may contain `|`, while `external_id` values may contain `/`. Stable across versions of the same logical document. The schema does not pattern-enforce the derivation; producers and validators enforce it (WF-15) |
| `idempotency.duplicate_policy` | enum `no_op, new_version` | yes | Producer intent on a repeated natural key. Invariant under both policies: same natural key plus same `original_file` hash is always a no-op |
| `idempotency.version_kind` | enum `initial, revision, rescan` | no (default `initial`) | Distinguishes a changed document (`revision`) from a re-scan of the same paper (`rescan`); a hash alone cannot distinguish them |
| `idempotency.supersedes_content_hash` | string, 64 hex | conditional | Required by the schema when `version_kind` is `revision` or `rescan`: links the new version to the prior `original_file` hash. Absent with a differing hash means quarantine (ambiguous changed-versus-rescan) |
| `provenance_ref` | string, 1-2048 chars | yes | Opaque pointer only. WF-07 owns the provenance schema (segments, page/bbox, timestamps, signatures); this contract must not grow segment fields |
| `failure_state.state` | enum `pending, accepted, quarantined, rejected` | yes | Ingest outcome; quarantine is a first-class state, not a log line |
| `failure_state.reason_code` | string slug | conditional | Required by the schema when the state is `quarantined` or `rejected`; machine-readable, prose lives elsewhere |
| `received_at` | date-time | no | Receipt time at the boundary; useful for mail ordering, not identity. Mirroring it into a Paperless Date custom field loses the time of day, which is acceptable only because the beside-Paperless value is authoritative |

## Paperless v3.5.1 mapping

Paperless custom fields hold one value per document and their type is immutable after
creation (Text, Boolean, Date, URL, Integer, Number, Monetary, DocumentLink, Select, plus
`longtext` in source). "Mirror" below means a non-authoritative copy for search and UI.

| Contract field | Paperless v3.5.1 home |
|---|---|
| `contract_version`; `content_hash.algorithm` and `.basis`; `source.mime_type` and `.size_bytes` | **Beside Paperless** (manifest/store). A mirror custom field would invite local invention |
| `tenant_boundary_class` | Beside (access context) plus mirror: a Select custom field and/or tag `boundary:<value>`. Native permissions (owner and groups) enforce access; they do not classify |
| `source_kind` | Tag convention `kind:<value>`, uniform including audio/video/image; mirror with DocumentType only for document-like kinds |
| `source.system`, `source.external_id` | Mirror: Text custom fields `source_system`, `source_external_id`. Paperless enforces no uniqueness on them (since v3 duplicates only warn), so uniqueness is beside Paperless |
| `source.original_filename` | Native consumed filename at ingestion; the authoritative value stays beside Paperless because storage-path templates may rename |
| `content_hash.value` | Native `checksum` if and only if the basis is `original_file` and the bytes are the consumed original; `archive_checksum` if and only if the basis is `archived_pdfa`. A `normalised_text` hash lives beside Paperless only. Runtime equivalence NOT VERIFIED |
| `storage_roles.*` | Beside (deployment config). Paperless storage-path and archive generation are destination mechanisms, not a role registry |
| `idempotency.*` | Beside, in ingestor state (natural-key index, version lineage). Optional Select mirrors (`version_kind`) for display only |
| `provenance_ref` | Mirror: URL custom field. DocumentLink is document-to-document only; the external provenance graph is beside Paperless (WF-07) |
| `failure_state.*` | Tag `state:quarantined` for visibility plus a beside-Paperless state machine. The trash and duplicates tabs are not a quarantine model |
| `received_at` | Mirror: Date custom field (time of day lost, see field table); the beside-Paperless value is authoritative |

**Paperless cannot store these authoritatively, so downstream projects must reference the
contract fields and never invent local equivalents:** contract version; hash algorithm and
basis and the normalised-text hash; natural-key uniqueness and version lineage (`supersedes`,
rescan-versus-revision); storage-role resolution; the quarantine state and reason taxonomy;
and the provenance graph (WF-07).

For context, the baseline also records as absent in Paperless: per-page text, layout/bbox,
signature awareness and segment provenance. Those stay in WF-07 and the backend, not in
Paperless fields.

## Examples

| File | Verdict | Why |
|---|---|---|
| [`valid-scanned-bundle.json`](schemas/examples/valid-scanned-bundle.json) | valid | All required fields present, closed enums, hash bound to the original bytes. A later differing hash with `version_kind: "rescan"` plus `supersedes_content_hash` means the same paper re-scanned; with `"revision"` it means a changed document |
| [`valid-video-source.json`](schemas/examples/valid-video-source.json) | valid | Only `source_kind` and MIME differ from the document example: the same contract covers media. Transcript timestamps, if any, live behind `provenance_ref` (WF-07/WF-10), not in this manifest |
| [`invalid-missing-hash.json`](schemas/examples/invalid-missing-hash.json) | invalid | `content_hash` is required; without algorithm, value and basis there is no byte identity, so no idempotency or duplicate decision is possible |
| [`invalid-unknown-major.json`](schemas/examples/invalid-unknown-major.json) | invalid for v1 consumers | The pattern restricts the major to `1`; unknown majors must be rejected, never silently coerced |

## Versioning and compatibility

- **Major (`1.x.y` to `2.0.0`):** removing or renaming a field, changing a field's meaning,
  tightening required-ness, changing enum semantics, or changing natural-key derivation.
  Consumers must reject unsupported majors outright.
- **Minor (`1.1.0`):** adding an optional field or enum value. Producers must not emit
  features above the negotiated minor. Note the `additionalProperties: false` tension: a
  strict v1 validator rejects unknown fields, so a minor addition is safe only for consumers
  that validate leniently. New enum values are minor only if rejecting unknown values is safe
  for that consumer; otherwise they are major.
- **Patch:** clarifications and constraint fixes with no shape change to previously valid
  manifests.
- Within a major, old manifests stay valid forever. The hash `basis` semantics and the
  same-hash no-op invariant never change silently; changing either is a major bump.

## Verification

- Schema meta-validated as draft 2020-12 by the independent reviewer (run `012f55d8`).
- Local subset validator (no `jsonschema` package installed on this host; the subset covers
  exactly the keywords this schema uses): both valid examples pass, both invalid examples
  fail for the stated reason, and a probe manifest with `version_kind: "revision"` and no
  `supersedes_content_hash` fails. `PASS`.
- That local check caught a real defect the reviewer's pass had missed: the two `if`
  conditions originally matched vacuously when the guarded field was absent. Both now carry
  a `required` guard inside the `if`, which is what makes the conditional enforceable.
- **NOT RUN:** validation inside any consumer (Paperless, backend, media toolkit). WF-15
  decides how each consumer validates in CI.
