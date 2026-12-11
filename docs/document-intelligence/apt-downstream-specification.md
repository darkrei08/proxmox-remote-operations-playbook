# APT downstream specification (synthetic fixtures only)

**Status:** Design specification (issue #101, APT-SPEC). **Evidence class:** specification
plus generated synthetic fixtures; no parser, XSD validator, PEC endpoint or Paperless
instance was executed for this document (**NOT RUN**, see section 11). This document is the
downstream specification that WF-08 section 5 and the roadmap's APT phase point at; it
builds on the generic contracts in [ingestion-contract.md](ingestion-contract.md) (WF-04)
and [provenance-standard.md](provenance-standard.md) (WF-07), and on the generic/domain
split in [email-pec-signature-ingestion.md](email-pec-signature-ingestion.md) (WF-08).

## 0. Authorisation gate (blocking, first-class)

> **No `apt-paperless-ngx` repository is created by this specification. No institutional
> data, no real SUAP/MDA endpoint, no real PEC address and no real SIST/CIN/CIR code is
> used anywhere in it. Implementation of any downstream behaviour described here is gated
> on WF-01 authorisation resolving: repository ownership and institutional authorisation
> are separate decisions, deferred by [ownership-and-repository-hierarchy.md](ownership-and-repository-hierarchy.md)
> section 2 and "Alternatives weighed".**

- This deliverable is exactly three things: this specification, a deterministic synthetic
  fixture generator (`benchmarks/generate_apt_fixtures.py`), and its small committed
  synthetic corpus (`benchmarks/apt-fixtures/`). Nothing else is authorised by it.
- Every fixture value is synthetic: `example.invalid` addresses, `SYNTH` code markers,
  synthetic persons and structures, namespace `http://example.invalid/apt-synthetic/...`.
  A value that singles out a real record or person must never appear here (WF-01 section 5).
- The roadmap permits APT work to "start on synthetic fixtures in parallel with
  V0.1/V0.2" ([roadmap-and-implementation-plan.md](roadmap-and-implementation-plan.md),
  APT downstream release row). That permission covers this specification and fixtures
  only; it is not authorisation to build the downstream project.
- Any proposal that needs the real repository, a real endpoint or an institutional
  identifier must cite WF-01 and name this gate as unresolved until the operator decides
  otherwise.

## 1. Prerequisites check

Status is taken from the evidence documents, not re-measured here. Rule for this ticket:
**the specification may proceed on synthetic fixtures; implementation stays gated** by
section 0 plus the residuals below.

| Prerequisite | Evidence | Verdict for this spec | Residuals named |
|---|---|---|---|
| V0-1 (#87) pinned Paperless-ngx v3.5.1 stack | `stacks/paperless/` scaffold; exercised end-to-end in [#89 ingestion evidence](../../benchmarks/ingestion-evidence.md), [#89 IMAP retention evidence](../../benchmarks/mail-rule-imap-evidence.md), and [#91 stack baseline](../../benchmarks/stack-ocr-baseline.md) (digest-pinned images, byte-identical originals, OCR text layer) | **Available, scoped.** The pinned stack exists and synthetic ingest/OCR paths are measured | #89 acceptance is measured on synthetic fixtures. Live mailbox providers, TLS/OAuth2, and destructive mail actions remain NOT VERIFIED deployment choices; no downstream claim here depends on them |
| V0-3 (#90) WF-04/WF-07 manifest library | `scripts/paperless/manifest.py` (merged PR #119); exercised offline by `benchmarks/isolation_check.py` (12 checks: accept, duplicate no-op, quarantine reasons) in [#93 evidence](../../benchmarks/isolation-evidence.md) | **Available for the manifest/ledger slice** (natural key, validation, quarantine, cache key) that sections 2-3 consume | The library implements generic shapes only; all APT semantics in sections 3-9 are downstream design, not library behaviour |
| V0-5 (#92) backup/offline verification | [#92 backup-restore evidence](../../benchmarks/backup-restore-evidence.md): restore reproduces documents and hashes (3/3 MATCH), offline ingest+OCR proven, search proven for simple terms (R2), per-deployment sets proven (R4) | **Available with framed residuals.** Export design in section 8 may rely on restore reproducing hashes | **R3:** update-check behaviour only bounded by probes (front-end NOT RUN). **Cross-deployment framing (R5/test 6):** restore is a CLI, operator-authorised tool; the native importer is *not* a boundary control and partially mutates a non-empty foreign target before crashing. Section 8 is written under that framing, not around it |
| V0-6 (#93) isolation (WF-13) | [#93 isolation evidence](../../benchmarks/isolation-evidence.md): tests 1-4, 7, 9 `PASS-refused`; test 5 `NOT VERIFIED`; test 6 `FAIL-observed`; test 8 network `FAIL-observed` on the generic profile. Acceptance explicitly **not met**; #93 stays open | **Available as a negative-evidence baseline.** Sections 8-9 must not claim boundaries #93 showed do not hold (importer refusal, generic-profile egress denial) | **Live-embedding/reframing:** test 5 could not be run because the native stack has no embedding index; retrieval isolation remains to be reframed and proven against a real embedding deployment. Tests 6 and 8 remain open residuals |

No prerequisite blocks writing this specification on synthetic fixtures. Every one of them
blocks presenting the downstream behaviour as implemented or verified.

## 2. Generic contracts consumed, and the downstream boundary

This specification consumes the generic contracts as-is; it adds no field to them.

- **Manifest (WF-04).** One manifest per logical source: `contract_version`,
  `tenant_boundary_class` (enum `personal, household, professional, institutional,
  public` - a boundary *class*, never an institution name), `source_kind`, `source.system`,
  `source.external_id`, `content_hash {algorithm: sha256, value, basis}`, `storage_roles.*`
  (roles, never host paths), `idempotency {natural_key, duplicate_policy, version_kind,
  supersedes_content_hash}`, `provenance_ref`, `failure_state {state, reason_code}`,
  `received_at`. Natural key derivation is fixed:
  `tenant_boundary_class || "|" || source.system || "|" || source.external_id`, no component
  containing `|` ([ingestion-contract.md](ingestion-contract.md), [provenance-standard.md](provenance-standard.md) section 2).
- **Hash/provenance (WF-07).** Source identity is the `original_file` hash; values of
  different bases are never compared. The provenance record carries ordered `transforms[]`,
  `parents[]` (hashes a version derives from), lineage (`document_version_seq`,
  `version_kind`, `supersedes_content_hash`) and the WF-04 `failure_state` only - processing
  status (`running|partial|complete|failed`) is a separate vocabulary mapped in exactly one
  place (WF-07 section 2.1). Citations resolve `(segment_id, processing_fingerprint)` and are
  never edited in place.
- **Quarantine (WF-04 + WF-08).** `failure_state.state` is one of `pending, accepted,
  quarantined, rejected`; quarantine is a first-class beside-Paperless state with a
  machine-readable `reason_code` (e.g. WF-08's `header_type_mismatch`,
  `mail_resource_limit`, signature outcomes `signature_invalid|expired|revoked|
  check-unavailable|unverifiable-offline`). Original bytes stay read-only in the source drop.
- **Citation chain.** A downstream assertion (a classification, a correlation, a match) is a
  provenance transform whose inputs/outputs are hashes, so a reviewer can walk from the
  assertion back to the exact source bytes. Section 9's audit trail is built from these.

**Downstream boundary (restated from WF-08 section 5).** The generic stack transports
opaquely: MIME tree and per-part hashes, envelope headers byte-intact, `daticert.xml` as an
opaque XML part (well-formedness, root/qname, byte hash), signature verdicts, XML
well-formedness plumbing. **APT owns semantics:** what a receipt proves, SUAP/MDA field
meaning, SCIA classification, SIST/CIN/CIR matching, dossier reconstruction. Everything in
sections 3-9 lives on the APT side of that line; nothing in it may be implemented by
interpreting enum/header values in generic code.

## 3. PEC / daticert downstream model

Receipt types are a **PROPOSED synthetic vocabulary** aligned to the transport facts in
WF-08 section 2 (`X-TipoRicevuta`, `daticert/@tipo`): `accettazione` (acceptance),
`consegna` (delivery), `errore` (error). The complete header-to-`tipo` mapping is downstream
+ NOT VERIFIED (section 11); disagreement between a present header type and a present `tipo`
quarantines generically as `header_type_mismatch`, with the mapping table supplied by APT.

`daticert.xml` field extraction model - the fields below are **PROPOSED extraction targets**,
i.e. the element names the synthetic fixtures carry. They are labelled synthetic vocabulary
and are **not verified against real gestore specifications** (NOT VERIFIED, section 11):

| Extraction target (fixture element/attribute) | APT use (proposed) | Generic layer records only |
|---|---|---|
| `postacert/@tipo`, `intestazione/tipoRicevuta` | receipt kind: acceptance / delivery / error | opaque attribute values, root qname |
| `intestazione/riferimentoMessageId` | correlation target (original Message-ID) | opaque text, byte hash of the part |
| `intestazione/identificativoRicevuta` | APT receipt identifier (proposed) | opaque text |
| `intestazione/erroreSintetico/@codice`, text | error receipt detail (proposed) | opaque text |
| `dati/mittente`, `dati/destinatario`, `dati/gestore`, `dati/dataOra` | envelope correspondence (proposed) | opaque text, never interpreted |

Correlation and idempotency (WF-04 shape, applied downstream):

- Each receipt is its own source: `source.system` = the PEC channel role (synthetic in
  fixtures), `source.external_id` = the receipt's own Message-ID, natural key
  `institutional|pec|<receipt Message-ID>` under the derivation rule of section 2. A receipt
  **never replaces the original's natural key**; it links to the original via
  `provenance_ref` plus the `riferimentoMessageId`/`X-Riferimento-Message-ID`/`In-Reply-To`
  values, kept byte-intact by the generic layer and interpreted here.
- Same natural key + same `original_file` hash: **no-op**, always (both duplicate policies).
- Same natural key + different hash without `version_kind`/`supersedes_content_hash`:
  quarantine (ambiguous changed-versus-rescan). With them: `revision` or `rescan` per the
  producer assertion, lineage recorded; similarity never auto-classifies the difference.
- A receipt whose correlation target does not resolve to an ingested original is
  quarantined (`reason_code` proposed: `pec_correlation_unresolved`) and enters the section 9
  queue; it is not attached to a dossier by guesswork.
- Whether an acceptance/delivery receipt completes any administrative act is an APT legal
  interpretation (proposed dossier event, section 7), never a generic-layer inference. The
  generic opaque-transport boundary of section 2 applies unchanged: generic code moving a
  receipt must not be able to tell, or care, which `tipo` it carried.

## 4. SUAP / MDA XML submission model

Envelope fields are the fixture's synthetic shape (`suap/mda-submission.xml`, namespace
`http://example.invalid/apt-synthetic/suap-mda/v1`, `schemaVersion="synthetic-v1"`):
`EnteSintetico`, `Pratica {IdentificativoPratica, ProtocolloSintetico, DataPresentazione}`,
`Richiedente {Denominazione, Mittente}`, `Allegati/Allegato {NomeFile, MimeType, Bytes,
Sha256}`. All values synthetic; the shape is a proposal, not a captured real envelope.

- **XSD-first rule (PROPOSED, from WF-08 section 4).** Each schema identifier is pinned to an
  XSD artifact (digest recorded in the provenance transform that validates against it).
  Order: well-formedness, then XSD validation, then field extraction. An unpinned or
  mismatched XSD is not "close enough": domain extraction does not run.
- **No-XSD fallback.** Generic extraction only: well-formedness verdict, root
  element/qname/namespace, size/depth limits. No field semantics are invented, and the
  submission quarantines for APT purposes (`reason_code` proposed: `xsd_unpinned`) until an
  XSD is pinned. XSDs for administrative payloads are downstream artifacts (WF-08).
- **Attachment manifest.** Every `Allegato` entry's `Sha256` and `Bytes` are verified against
  the received attachment bytes before acceptance; a mismatch quarantines the submission
  (`reason_code` proposed: `attachment_hash_mismatch`), never silently repairs it.
- **Outcome mapping (PROPOSED synthetic event names, no legal meaning claimed):**
  valid submission -> dossier event `suap.submitted`; PEC acceptance correlated (section 3)
  -> `suap.acceptance-recorded`; PEC delivery -> `suap.delivery-recorded`; error receipt or
  validation failure -> `suap.outcome-recorded` with the reason in provenance. Mapping a
  receipt to "the procedure is complete" is APT business, gated by section 0.

## 5. SCIA classification

Classification inputs are document-type *signals*, never decisions:
`document_type_signals` (e.g. form/template identifiers), `form_template_synthetic`,
`declared_activity_code_synthetic`, `attachment_kinds_synthetic`, and the correlation
channel (`scia/classification-sample.json` carries one synthetic instance of each).

- **Class vocabulary is synthetic.** The fixture's `expected_synthetic_class`
  (`scia-synthetic-class-alpha`) is a placeholder label demonstrating the shape, with
  `classification_status: "proposed"`. No real SCIA class list is represented or verified.
- Signals may *propose* a class; they never settle one. A proposed classification enters the
  section 9 verification queue with its input hashes.
- **Human-verification override.** A named operator (section 9) confirms or replaces the
  proposed class; the override is a new provenance transform, the proposal stays in history.
- **No silent auto-classification to legal effect.** Until human confirmation, the class has
  `legal_effect: "none-automatic"` (fixture field) and cannot complete parts of a dossier
  (section 7 completeness states respect this).

## 6. SIST / CIN / CIR entity resolution

Entity kinds (all codes synthetic `*-SYNTH-*` in `entities/sist-cin-cir.json`):
`sist_structure`, `cin_host` (references a structure), `cir_operator` (references a host).
Real code formats are NOT VERIFIED (section 11); the fixture asserts no format claim.

- **Matching keys (synthetic).** Exact code match is the only automatic link. Fuzzy keys are
  normalised name + synthetic municipality; they *propose* a match with a `confidence_synthetic`
  score against a `confidence_threshold_synthetic` (fixture: 0.87 < 0.95;
  the 0.87 value is illustrative and asserted in the fixture, not computed
  by a named metric - no fuzzy metric is specified yet, see section 11).
- **Guardrails.** Below threshold, a fuzzy candidate (`fuzzy_duplicate_candidate`) requires
  human confirmation from the section 9 queue; above threshold it is still recorded as a
  proposal with its keys and score, and the link is applied automatically ONLY as a
  reversible proposal link - merge into one entity still requires the operator-confirmed,
  append-only merge event below (review 1f16d5c1 clarification). No merge ever happens silently, and a low-confidence
  candidate never auto-links a dossier.
- **Merge/split audit.** A merge is an append-only provenance event (candidate pair, keys,
  score, operator decision); a split likewise records which links were removed and why.
  Codes are never rewritten in place: a corrected identity is a new record linked by
  provenance, so the pre-merge state stays reconstructible (section 7).

## 7. Administrative dossier reconstruction

A dossier is **not a folder**: it is an ordered set of linked sources - PEC receipts
(section 3), the SUAP submission (section 4), the SCIA instance and its classification
(section 5), integrations/outcomes - connected through provenance `parents[]` and links
(correlation refs, entity refs), each link carrying the producing transform and actor role.

- **Completeness states (PROPOSED):** `incomplete` (a required link or hash is missing),
  `pending-verification` (all sources present, human checks outstanding), `verified-complete`
  (sources present and verified), `conflict-quarantined` (a section 9 quarantine applies).
  These are APT workflow states, not legal states.
- **Reconstruction from hashes only.** Rebuilding a dossier means: walk the parent/link
  graph, recompute every `original_file` hash, and fail closed - a missing or mismatching
  source yields `incomplete`, never a fabricated placeholder. Ordering follows
  `received_at`/provenance timestamps; order is presentation, hash agreement is identity.
- Research gate: a dossier can be reconstructed from the export package in section 8 alone,
  without the live Paperless instance, because identity lives in the hashes and links.

## 8. Structured folder exports

Export package layout (PROPOSED):

```
export-<dossier-id-synthetic>/
  manifest.json          # package manifest: entries, hashes, contract version
  checksums.sha256       # one "sha256  path" line per preserved file
  originals/             # preserved originals, byte-identical, read-only
  derived/               # renditions/extraction outputs, each hashed with its basis
  provenance/            # WF-07 records for every source and transform
  dossier.json           # ordered link list (section 7) + completeness state
```

- The checksum manifest covers *every* file in the package (originals and derived alike,
  each under its own hash basis per WF-07); `manifest.json` binds paths to hashes so a
  renamed file is detectable, not silently re-homed.
- **Verify-on-import rule.** Before any import, recompute all hashes and compare against
  `checksums.sha256` + `manifest.json`. Any mismatch refuses the import (quarantine of the
  package, section 9). Verification is a precondition step run by the operator, outside and
  before the importer.
- **Boundary framing from #92/#93 evidence (section 1).** The native Paperless importer is a
  CLI operator tool, not a boundary control: pointed at a non-empty foreign deployment it
  partially overwrites DB rows before crashing (#93 test 6), and cross-deployment restore has
  no HTTP surface (#92 R5). Therefore: exports are imported only by an explicit operator
  action, into a verified-empty or explicitly designated target, after the hash check above.
  Nothing in this design claims the importer itself refuses a bad target.

## 9. Human verification

- **Queues.** Verification work arrives only through quarantine/review states: WF-04
  `quarantined` manifests and their `reason_code`s (`header_type_mismatch`,
  `signature_*`, `natural_key_mismatch`, `missing_required_field`,
  `attachment_hash_mismatch`, `xsd_unpinned`, `pec_correlation_unresolved` and entity
  fuzzy-below-threshold candidates, the last three PROPOSED slugs from sections 3, 4, 6),
  plus proposed classifications (section 5) awaiting confirmation. The queue is derived from
  states, never from a side list.
- **Who can approve.** Approval is a named **operator role** acting interactively
  beside Paperless (the same class of actor WF-07 records as `actor_role`). A connector/API
  **token can never approve**: tokens are transport credentials for ingestion paths, and a
  token-presented request that attempts an approval action is refused and audit-logged.
  This mirrors #93's separation: credentials move bytes between deployments; they do not
  confer judgement inside one.
- **Audit trail, append-only.** Every decision (confirm class, resolve correlation, confirm
  or reject a fuzzy match, release or reject from quarantine) is appended as a provenance
  transform: actor role, timestamp, prior state, new state, input/output hashes. Decisions
  are never edited or deleted; a changed mind is a new entry superseding the old (WF-07
  lineage semantics). Original bytes are never modified by a decision.

## 10. Fixture corpus design

Generated by `benchmarks/generate_apt_fixtures.py` (deterministic seed `20261211`, stdlib
only, generator version `1.0.0`) into `benchmarks/apt-fixtures/`:

| Fixture set | Files (kind) | Purpose |
|---|---|---|
| `pec/` | `original.eml` (pec-original), `accettazione.eml` (pec-receipt-acceptance), `consegna.eml` (pec-receipt-delivery) | Synthetic PEC-style messages; receipts carry a `daticert.xml` part and correlate to the original via Message-ID / `X-Riferimento-Message-ID` / `In-Reply-To`. Unsigned by design (see section 11) |
| `suap/` | `mda-submission.xml` (suap-mda-submission) | Synthetic SUAP/MDA envelope with verified attachment hashes |
| `scia/` | `classification-sample.json` (scia-classification) | Synthetic classification inputs + proposed synthetic class |
| `entities/` | `sist-cin-cir.json` (entity-resolution) | One SIST structure pair forming the expected fuzzy-duplicate candidate, plus CIN host and CIR operator records |
| (root) | `manifest.json` | `{fixture_id, path, sha256, bytes, kind, synthetic: true}` per file, plus generator seed/version and `fixture_count` |

Verify and regenerate:

```sh
python3 benchmarks/generate_apt_fixtures.py
python3 benchmarks/generate_apt_fixtures.py --check benchmarks/apt-fixtures/manifest.json
python3 -m unittest tests.benchmarks.test_apt_fixtures -v
```

`--check` recomputes every hash and count against the manifest and exits non-zero on any
mismatch; double-generation is byte-identical (asserted in the test suite).

## 11. NOT VERIFIED

- **NOT RUN:** any PEC/SUAP/SCIA parser or endpoint, any XSD validation, any Paperless
  consumption of these fixtures, signature validation (fixtures are deliberately unsigned;
  no synthetic `smime.p7m` was generated), entity-matching execution. Tests parse and hash
  fixtures in stdlib Python only.
- **NOT VERIFIED:** real SUAP/MDA XSDs and envelope shapes; gestore-specific `daticert.xml`
  variants and the complete header/`tipo` mapping vocabulary (WF-08 likewise); real
  SIST/CIN/CIR code formats and matching rules; real SCIA class vocabulary.
- **NOT VERIFIED:** legal effects of any receipt, classification, match or completeness state
  described above. Every such mapping in sections 3-9 is a PROPOSED synthetic proposal.
- **NOT VERIFIED:** WF-01 authorisation (section 0). Until it resolves, this specification
  and its fixtures are the entire authorised scope.
