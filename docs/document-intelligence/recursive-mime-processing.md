# Recursive MIME processing (generic layer, #99)

**Status:** implemented beside Paperless. **Scope:** generic transport
layer only, per `email-pec-signature-ingestion.md` sections 1-2 and the
section 5 generic/downstream split: this stack owns the MIME tree,
per-part MIME type/size/SHA-256, charset and defect outcomes. Field
semantics stay downstream. The code in `scripts/email/recursive_mime.py`
contains no PEC interpretation of any kind: no envelope-XML parsing, no
header semantics beyond transport metadata (content type, charset,
filename, content disposition), and the record does not even carry
envelope header values (From/To/Subject/Date and any vendor header are
not recorded). Test 8 in `tests/email/test_recursive_mime.py` guards
this: a synthetic message with PEC-looking headers produces a record
whose keys and values contain no PEC/daticert field names.

## Pipeline flow

```text
source .eml (path or bytes)
  -> SHA-256 over verbatim bytes; copy to out/originals/<root_sha>.eml
     (source never modified; content-addressed, reused if present)
  -> email.parser.BytesParser(policy=default).parsebytes
  -> walk the MIME tree (path "0" = root, children "0.1", "0.2", extends
     into nested messages); per node record transport metadata, defects,
     decoded-payload size + SHA-256
       multipart container -> record, then recurse into children
       message/rfc822      -> record linked_source(parent, root, depth,
                              path); serialize nested message to
                              out/linked/<sha>.eml; recursion CONTINUES
                              into it (inner root adopts the rfc822
                              node's path at depth+1, its children
                              extend path and depth further)
       text leaf           -> hash CTE-decoded bytes as-is, no file
       non-text leaf       -> decoded bytes to out/parts/<sha>.bin (dedup)
  -> canonical sorted JSON record to out/records/<record_sha>.json
     (CJ-1 style as in #98: sorted keys, compact, NFC, no floats;
      filename is <record_sha>.json, the file holds exactly the hashed
      bytes, no self-referential envelope fields)
```

CLI: `recursive_mime.py <source.eml> --out-dir DIR [--max-depth N]
[--max-parts N] [--max-part-bytes N] [--max-total-bytes N]`, exits
`0` complete, `3` quarantined, `2` IO/usage. Library:
`process_eml(path_or_bytes, *, out_dir, ...)` returns the record dict
plus `record_sha256` / `record_path` envelope fields.

Honest limits:

- A linked source is the nested message **re-serialized** (`as_bytes()`),
  not a raw byte slice of the outer source. Its SHA-256 covers that
  serialized form; re-runs reproduce it deterministically.
- Text parts: SHA-256 over the transfer-decoded payload bytes **as-is,
  in the declared charset**. No transcoding to UTF-8 is attempted, and
  no payload file is written for text parts.
- Multipart containers are recorded with size/SHA-256 over their
  serialized form; no parts file, and container size does not count
  toward the total-bytes limit (their leaves do).
- Attachments that are archives (zip etc.) are stored **opaquely** as
  decoded bytes. There is no archive recursion at this layer.
- Memory: the whole input is read into RAM and payloads are decoded /
  serialized in RAM before the size checks apply. The limits bound
  disk/record size and walk count, **not memory use**; a large input
  costs memory regardless of the limits below.

## Limits

All limits fail into the quarantine record, never as exceptions, and
the originals copy is always preserved.

| Limit | Default | Rationale | On exceedance |
|---|---|---|---|
| `max_depth` | 5 | Depth counts multipart container levels **and** `message/rfc822` levels (each descent adds 1; root is 0). Covers normal forward chains (outer -> forward -> forward) while bounding recursion; the design research proposed a cap of 10 for a heavier parser, 5 here because every level is also linked/hashed | Stop descending that branch (a linked source beyond the limit is not stored); `mime_depth_exceeded`; shallower branches still recorded |
| `max_parts` | 100 | Generous for legitimate mail (bodies + attachments + containers + linked sources; each linked source consumes 1 unit of this budget); bounds record size and walk cost | `mime_too_many_parts` when recorded parts + linked sources reach `max_parts`; further parts not processed |
| `max_part_bytes` | 10 MiB | Per-part decoded payload bound, aligned with common mail infrastructure attachment caps | Metadata only for that part (size/SHA-256 recorded, **no payload file**); `mime_part_too_large` |
| `max_total_bytes` | 25 MiB | Total decoded budget across all leaves (containers and linked serializations excluded to avoid double counting); bounds disk beside Paperless | `mime_total_too_large`; no payload file for the exceeding part; further parts not processed |

Malformed input (parser defects from `part.defects`, defects recorded
lazily during decoding, strict base64 validation failure, undecodable
payload) quarantines the affected part with `mime_malformed` and the
defect names recorded on the part. A top-level message with no headers
at all, or a parser exception, quarantines the whole record with
`mime_malformed` and an empty parts list.

Note the stdlib decoder tolerates invalid base64 silently on some
access paths, so base64 payloads are additionally validated strictly
(`base64.b64decode(..., validate=True)`); failure yields an
`InvalidBase64Defect` name on the part.

## Record shape

Example from a test run (synthetic nested message: outer -> rfc822 ->
rfc822 -> `leaf.bin` attachment; hashes truncated, `record_path`
envelope omitted):

```json
{
  "record_kind": "mime-tree",
  "root": {"sha256": "98654fca3b2e...", "size_bytes": 1366, "filename": null},
  "state": "complete",
  "reason_codes": [],
  "limits": {"max_depth": 5, "max_parts": 100,
             "max_part_bytes": 10485760, "max_total_bytes": 26214400},
  "parts": [
    {"path": "0", "depth": 0, "mime_type": "multipart/mixed",
     "size_bytes": 1366, "sha256": "98654fca3b2e...", "charset": null,
     "filename": null, "defects": [], "disposition": null,
     "handling": "container"},
    {"path": "0.1", "depth": 1, "mime_type": "text/plain",
     "size_bytes": 11, "sha256": "8d4e1cbe7110...", "charset": "utf-8",
     "filename": null, "defects": [], "disposition": null,
     "handling": "text_no_file"},
    {"path": "0.2", "depth": 2, "mime_type": "multipart/mixed",
     "size_bytes": 950, "sha256": "aa5c1a020bd8...", "charset": null,
     "filename": null, "defects": [], "disposition": null,
     "handling": "container"},
    {"path": "0.2.2.2", "depth": 5, "mime_type": "application/octet-stream",
     "size_bytes": 10, "sha256": "f52b4b6b6531...", "charset": null,
     "filename": "leaf.bin", "defects": [], "disposition": "attachment",
     "handling": "stored"}
  ],
  "linked_sources": [
    {"kind": "linked_source", "sha256": "aa5c1a020bd8...", "size_bytes": 950,
     "parent_sha256": "98654fca3b2e...", "root_sha256": "98654fca3b2e...",
     "depth": 2, "path": "0.2"},
    {"kind": "linked_source", "sha256": "d9a399d6897a...", "size_bytes": 532,
     "parent_sha256": "aa5c1a020bd8...", "root_sha256": "98654fca3b2e...",
     "depth": 4, "path": "0.2.2"}
  ],
  "counts": {"parts": 7, "linked": 2, "quarantined_parts": 0}
}
```

Part fields: `path`, `depth`, `mime_type`, `size_bytes` (decoded
payload; serialized form for containers), `sha256`,
`charset`, `filename` (transport only), `defects` (parser/strict
defect class names), `disposition` (content disposition transport
fact), `handling` (`container` | `text_no_file` | `stored` |
`metadata_only` | `quarantined`). `counts.quarantined_parts`
counts parts with handling `quarantined`/`metadata_only` or with
defects. The full example has 7 parts (roots and bodies of all three
levels plus the leaf); the `0.2.1`, `0.2.2`, `0.2.2.1` entries are
elided above.

## State / reason codes

`state` is `quarantined` iff `reason_codes` is non-empty, else
`complete` (this mirrors the manifest conventions in
`scripts/paperless/manifest.py`: fail-closed quarantine with reason
codes, never a crash on bad input).

| Reason code | Meaning |
|---|---|
| `mime_depth_exceeded` | A node exceeded `max_depth`; that branch was not descended |
| `mime_too_many_parts` | Recorded parts + linked sources reached `max_parts`; processing stopped |
| `mime_part_too_large` | Decoded part (or linked serialization) exceeded `max_part_bytes`; metadata only, no payload file |
| `mime_total_too_large` | Cumulative decoded leaf bytes exceeded `max_total_bytes`; processing stopped |
| `mime_malformed` | Parser/defect or strict-base64/undecodable failure on a part, or unparseable top-level message |

## NOT RUN

- **`daticert.xml` semantics (#100):** XML parts are transported and
  hashed opaquely (well-formedness is not even judged here); parsing
  fields and legal meaning is downstream.
- **PEC header interpretation:** not implemented and not recorded;
  vendor/PEC header values never enter the record.
- **Paperless ingest wiring:** no Paperless instance was contacted;
  outputs are files beside Paperless for a future consumer.
- **Zip/archive recursion:** attachments are stored opaque.
- **Charset transcoding:** raw payload bytes are hashed as-is.
- **Pure `message/rfc822` chains are covered** (not a NOT RUN item): a
  regression test builds a 12-deep pure chain with no multipart
  wrappers; with `max_depth=3` (or a small `max_parts`) it quarantines
  with only the within-budget linked sources recorded and the leaf
  never reached.

Verified by `python3 -m unittest tests.email.test_recursive_mime`
(stdlib only): simple hashes + verbatim original, 2-level linked
chaining with leaf found, depth limit with shallow branches kept,
pure `message/rfc822`-chain depth and parts-budget limits, broken base64 and missing-boundary malformed handling, oversized-part
and total-limit metadata-only outcomes, too-many-parts, idempotent
re-run (same record SHA-256, identical file inventory), no-semantics
guard, CLI exit codes 0/3/2.
