# Generic email, PEC, signature and structured-XML ingestion

**Status:** Design research (WF-08, issue #71). **Evidence:** `PASS` = static primary source
read at a pinned tag via the GitHub API on 2026-12-10. **NOT RUN:** no parser, validator or
Paperless instance was executed. PEC facts rest on two independent implementations agreeing
(`danzipie/go-pec-tool`, `biagioT/java-pec-parser`), because the AgID normative text was not
fetched; official completeness is therefore **NOT VERIFIED** and is labelled as such below.

The ownership boundary here is WF-01's, and it is load-bearing: the generic parent owns
generic email and document ingestion; PEC semantics, administrative document types and
entity matching belong to `apt-paperless-ngx`. Section 5 draws that line explicitly, and
section 2 respects it: this document records the PEC envelope *shape* because generic code
must transport and hash it, but interpreting `daticert.xml` fields and correlating receipts
to procedures is downstream work.

## 1. MIME / EML / MSG

Paperless-ngx v3.5.1 native behaviour (baseline plus
`paperless-ngx/paperless-ngx@v3.5.1`, `src/paperless/parsers/mail.py`,
`src/paperless_mail/mail.py`):

| Aspect | Native behaviour | Gap for this stack |
|---|---|---|
| Mail rules | IMAP/OAuth2 import; scopes EML only / attachments only / everything; sender, subject, body and attachment-filename filters; UID processed-mail tracking (`_process_attachments`, `_process_eml`) | No natural-key/Message-ID uniqueness beside Paperless (WF-04 requires it) |
| EML parser (score 10, `message/rfc822` only) | imap_tools parse; text = Subject/From/To/CC/BCC plus attachment-name list plus Tika-extracted HTML and plain text; Gotenberg PDF rendition; `can_produce_archive=False`; headers exposed as metadata entries | Whole-document flattened text; no per-part provenance, hashes, or charset/defect report |
| Attachments | In attachments-only/everything scope each attachment is consumed as its own document, with the declared content type distrusted | In EML-only scope attachments stay inside the .eml; nested/forwarded `message/rfc822` parts are not split into linked documents |
| MSG, encoding, size/depth bounds | Not supported (MSG absent from the parser registry) | No .msg path; no explicit part-count, depth or decoded-size limits found in the parser source |

Candidates (licences per the licence register, rechecked 2026-12-10):

| Tool | Licence / release | Strengths (evidence) | Limits / verdict |
|---|---|---|---|
| SpamScope/mail-parser | Apache-2.0, release 4.15.0 (2026-12-09) | Structured headers/bodies/attachments, MIME tree, defects-as-data (charset, boundary, date, address defects), forensic recovery. Its README "Resource limits" bounds per-message parser work at 32x tree size, 1 Mi to 32 Mi chars, names omissions by defect rather than truncating, and errors on recursion at about 250 levels. Input size itself must be bounded by the caller | The budget bounds parser copies, not the input. PROPOSED caller-enforced input cap plus a nesting-depth cap of 10 (ESTIMATE parameter, to be tuned). Its .msg support delegates to `extract-msg`; importing that GPL backend in-process would change the boundary, so run it as a separate service/subprocess if used |
| TeamMsgExtractor/msg-extractor (`extract-msg`) | GPL-3.0*, v0.58.3 (register) | OLE2/MSG extraction, attachments, embedded-MSG handling (`--skip-embedded` / `--extract-embedded`), RTF and HTML output (README CLI) | GPL: service/CLI only per the register, never merged into permissive code |
| emersion/go-message | MIT, v0.18.2 (2025-01-13), pushed 2025-02-16 | Streaming RFC 5322/2045/2046/2047/2183 parser; charset decoding via a side-effect import (README) | Maintenance signal is stale (about 22 months to 2026-12-10, ESTIMATE); no MSG. A candidate only as a Go sidecar for envelope walking |

PROPOSED generic mail pipeline: hash the original bytes (WF-04 `basis=original_file`); parse
in a no-network sandbox with input/part/depth caps; emit one manifest per logical message
(`source_kind=email`, `external_id` = Message-ID plus part index), one per attachment part,
and recurse into nested `message/rfc822` parts under the depth cap. HTML is never rendered or
executed; extracted text is untrusted data (register threat sketch). Parts exceeding budget
quarantine with `reason_code=mail_resource_limit`, never silently truncated.

## 2. PEC envelope shape (transport facts; semantics are downstream)

A PEC message is `multipart/signed` (S/MIME, detached `smime.p7s`) containing a
`multipart/mixed` with a `multipart/alternative` gestore notification (text/plain +
text/html), `application/xml` `daticert.xml`, and `message/rfc822` `postacert.eml` (the
original message), plus the `application/pkcs7-signature` part (PASS: go-pec-tool README
tree, corroborated by java-pec-parser `PEC.java` fields `envelope, postaCert, datiCert,
originalMessage, certificateData`).

Discriminating headers observed in implementations (PASS, `PECConstants.java`):
`X-Trasporto` (`posta-certificata` / `errore`), `X-Ricevuta`, `X-TipoRicevuta`,
`X-Riferimento-Message-ID`, `X-VerificaSicurezza`. The `daticert.xml` root is `postacert`
with a `tipo` attribute and an `errore` attribute, and `intestazione`/`dati` child elements
(PASS, both implementations). **The field-level meaning of those elements is domain
semantics and belongs to `apt-paperless-ngx` (section 5); this stack transports
`daticert.xml` as an opaque XML part: well-formedness verdict, root/qname, byte hash, and
the header values above as opaque envelope fields.**

Two correlations *are* generic transport facts, because both implementations enforce them
and generic code must not corrupt them:

- A receipt's envelope references the original message (`X-Riferimento-Message-ID`,
  `In-Reply-To`/`References` against the original Message-ID). Keeping those header values
  intact and hashed is generic work; deciding that a delivery receipt completes any
  administrative procedure is not.
- Header-type agreement: the Go tool cross-checks the header receipt type against
  `daticert/@tipo` and treats disagreement as an error (`pec_parser.go`). The generic rule
  adopted here is narrower than the implementations' full mapping: **if a header receipt
  type and a `tipo` value are both present and not equal under the mapping the downstream
  project supplies, quarantine with `reason_code=header_type_mismatch`.** The complete
  header-value-to-`tipo` vocabulary mapping is **NOT VERIFIED** (no primary source was
  fetched); the downstream project owns that table.

A receipt is a separate source (`external_id` = its own Message-ID) linked to the original
via `provenance_ref`; it never replaces the original's natural key.

Tooling verdicts:

| Tool | Evidence (gh api, 2026-12-10) | Verdict |
|---|---|---|
| danzipie/go-pec-tool | MIT; 0 stars, 0 forks; created and last pushed 2025-08-18 (one day); no tags, no releases; fixtures `accettazione.eml`, `consegna.eml`; verifies S/MIME by shelling to OpenSSL; the parser ignores the `message/rfc822` part and has nil-return error paths (`pec_parser.go`) | REJECT for adoption; a readable reference for envelope shapes only. There is no maintained Go PEC library |
| biagioT/java-pec-parser | Apache-2.0; 24 stars, 9 forks, 4 open issues; latest release 6.0.0 (2026-06-16), pushed 2026-09-08; CI and CodeQL workflows; XXE-hardened `DocumentBuilderFactory` (DOCTYPE disallowed, `PECHandler.java`). Its README cites DM 2-nov-2005 and the Developers Italia catalogue (catalogue membership NOT VERIFIED independently) | BENCHMARK as a reference/service candidate; dependency licences NOT VERIFIED, audit before any use |
| alranel/go-pec-parser | MIT, 0 stars, no release (existence only) | NOT ASSESSED |
| esig/dss | LGPL-2.1*, 6.5.1 (register) | Signature validation of `smime.p7s` only; no PEC or `daticert` semantics |

**NOT VERIFIED:** the DM 2-nov-2005 text (URL in the java-pec README, not fetched),
gestore-specific header variants, whether every gestore emits every observed field, and the
complete header/`tipo` mapping vocabulary.

## 3. Signatures

| Option | Evidence | Role |
|---|---|---|
| esig/dss 6.5.1, LGPL-2.1* | Register PASS; modules `dss-cades`, `dss-pades`, `dss-xades`, `dss-asic-*` at tag 6.5.1 | JVM service/library for CAdES/PAdES/XAdES validation; link, do not merge source |
| pyHanko v0.38.2 (tag, no GitHub release), MIT | Register PASS; validation code under `pkgs/pyhanko/src/pyhanko/sign/validation/`; `pyhanko_certvalidator` errors including `ExpiredError`, `RevokedError`, `StaleRevinfoError`; README: PAdES B-B/B-T/B-LT/B-LTA, chain validation, diff analysis of post-signature incremental updates | Python-native candidate in the Paperless-adjacent worker; pin the tag exactly |
| Clean-room verdict adapter (register stance c) | Exerra/L3tum/mwckr REJECT (no licence) | PROPOSED: write only the verdict/mapping layer in-repo over pyHanko or a DSS service; never copy rejected code |

Containers: a CAdES `.p7m` is CMS `SignedData`; handling must distinguish enveloped from
detached content, verify the message digest against the content, the signer certificate
chain, and the signing-certificate and content-type attributes. The PEC/S-MIME `smime.p7s`
is the same container detached over a MIME part; canonicalisation details are NOT VERIFIED
here. PAdES lives inside the PDF (ByteRange, DSS dictionary, LTV material); post-signature
incremental updates are a tamper-detection input (pyHanko README).

Verdict model. A certificate can be **revoked** (a definitive fact) or merely
**unverifiable right now** (OCSP/CRL unreachable); those have different retry semantics and
must not share an outcome.

| Outcome | Meaning | WF-04 state |
|---|---|---|
| `valid` | Chain valid at signing time, digest matches, no revocation evidence at validation time | `accepted` |
| `invalid` | Digest/signature/chain failure, or content modified after signing | `quarantined`, `signature_invalid` |
| `expired` | Signing time outside certificate validity with no trusted timestamp/LTV covering it | `quarantined`, `signature_expired` |
| `revoked` | Certificate positively listed as revoked by its issuer at validation time | `quarantined`, `signature_revoked` (definitive; not retryable) |
| `check-unavailable` | Revocation status cannot be established because OCSP/CRL is unreachable or stale | `quarantined`, `signature_check_unavailable` (retryable when the checker is reachable again; never auto-accepted in the meantime) |
| `unverifiable-offline` | No pinned trust anchor or validation material available offline | `quarantined`, `signature_unverifiable_offline` (retryable when material arrives; never auto-accepted) |
| `unsigned` | No signature present and no signature claim made | `accepted` (the signature field is absent, distinct from `valid`) |

Quarantine is beside Paperless (WF-04 state machine plus the `state:quarantined` tag
mirror); original bytes stay read-only in the source drop. Trust anchors are a
deployment-pinned bundle changed only by explicit config change (PROPOSED); which store
ships by default is NOT VERIFIED.

## 4. XML

XSD-first (PROPOSED): pin the XSD per schema identifier alongside the contract; then
well-formedness, then XSD validation, then field extraction. With no XSD available, generic
extraction only: well-formed verdict, root element/qname/namespace recorded, never invented
semantics (which aligns with the section 5 split: XSDs for administrative payloads are
downstream artifacts).

XXE defence (PASS): `tiran/defusedxml` latest stable is v0.7.1 (2021-03, register); tags
include an unreleased v0.8.0rc2 (2023-09) and the last commit is 2023-10-24 (gh api). Verdict:
dormant; do not build on it as the sole defence. Python 3.13.5 stdlib introspected locally:
`xml.parsers.expat` exposes `XML_PARAM_ENTITY_PARSING_NEVER` /
`XML_PARAM_ENTITY_PARSING_UNLESS_STANDALONE` and `ExternalEntityRefHandler`/`UseForeignDTD`
hooks, but they are opt-in per parser, the stdlib has no defused high-level wrapper, and
`defusedxml` is not installed in this environment (NOT VERIFIED for target images).
PROPOSED defence in depth: expat with parameter-entity parsing NEVER, no external-entity
handler registered, an empty resolver, DOCTYPE rejected for envelope-style documents, input
size and element-depth caps, and no network during parse (mirroring the Java factory flags
in `PECHandler.java`).

Envelope versus domain: the transport envelope is the MIME headers, the opaque
`daticert.xml` part and the S/MIME signature (generic, section 5 left). The domain payload
is the XML body's own root element, namespace and fields (right). The same split applies to
PEC: `postacert.eml` is re-ingested as a normal email source, not parsed by PEC logic.

## 5. Generic / domain split

The left column is implementable without ever seeing an institutional document. Generic code
passes enum and header values through opaquely; it never interprets their legal or
administrative meaning. WF-01 assigns PEC semantics, administrative classification and
entity matching to `apt-paperless-ngx`, so they are on the right even where the raw bytes
arrive through generic ingestion.

| Generic (this stack owns) | Domain-specific (`apt-paperless-ngx` owns) |
|---|---|
| MIME tree, per-part MIME type/size/SHA-256, charset and defect outcomes | Which sender domains, subjects or attachment types are administratively relevant |
| Envelope fields as opaque values: From/To/Date/Subject/Message-ID/In-Reply-To/References, Received path, and the PEC header values of section 2 kept byte-intact | Correspondent identity resolution and administrative responsibility |
| Attachment extraction as documents; nested `message/rfc822` recursion under a depth cap | Dossier reconstruction across a chain of forwards |
| `daticert.xml` transported as an opaque XML part: well-formedness verdict, root/qname, byte hash, size/depth limits | Parsing `daticert.xml` fields (acceptance/delivery/error types, sender/recipient and gestore fields, identifiers, receipt kinds) and their legal meaning, including whether a receipt completes an administrative procedure |
| Header/`tipo` disagreement quarantine (`header_type_mismatch`) under a mapping table supplied by the consumer; the mapping itself NOT VERIFIED here | The header-value-to-`tipo` vocabulary, gestore-variant handling, receipt-to-original correlation rules as administrative evidence |
| Each receipt ingested as its own source, linked via `provenance_ref`; the original's natural key untouched | Protocol registration and extraction, SCIA classification, SUAP/MDA semantics |
| Signature verdict (section 3 vocabulary, revoked separate from check-unavailable), signer certificate fingerprint, signing time, qualified-status passthrough | Whether a given signer or certificate class satisfies an institutional requirement |
| XML well-formedness and XSD-verdict plumbing, root element/qname/namespace, size/depth limits | Domain XSDs and the field semantics of SUAP/SCIA payloads |
| Any identifier-shaped strings in headers/body carried as opaque text inside the part that contains them | SIST, CIN and CIR extraction, validation, matching and cross-referencing (explicitly downstream per WF-01) |
| WF-04 manifest: natural key, hash+basis, version_kind/supersedes, failure_state/reason_code, provenance_ref | Tenant or institutional naming behind `tenant_boundary_class` values |
| Envelope addresses stored only in beside-Paperless provenance | Any retention, disclosure or reporting rule for those addresses |

## 6. Synthetic fixture plan (plan only, NOT RUN)

All fixtures use `example.test` / `example.invalid` names and synthetic persons; no real
addresses, names or documents.

- Synthetic `.eml`: generated with Python `email.message.EmailMessage`: encoded-word subject,
  plain and HTML bodies, one text attachment, one nested `message/rfc822` forward containing
  a second synthetic message with its own Message-ID. Variants: oversized part, depth-12
  nesting, invalid charset declaration, boundary collision.
- Synthetic signed `.p7m`: a throwaway self-signed cert (`openssl req -x509 -newkey rsa:2048
  -subj "/CN=Synthetic Test Signer/O=Example Test/C=IT" -days 30`), then `openssl cms -sign
  -binary -in payload.txt -signer cert.pem -inkey key.pem -out synthetic.pdf.p7m -outform
  DER`; plus a detached S/MIME variant over a synthetic MIME part. Negative variants planned:
  one flipped byte in the payload (`invalid`), a detached signature with missing content
  (`unverifiable-offline`). An expired-certificate fixture is NOT VERIFIED as generatable
  with plain `openssl req` (it needs CA `-startdate`/`-enddate` or equivalent); plan only.
- Synthetic PEC envelope: a hand-assembled `multipart/signed` with a fake `daticert.xml`
  acceptance part, a synthetic `postacert.eml` part, signed with the throwaway cert via
  `openssl cms -sign`. Negative variant: a header receipt type disagreeing with the
  `daticert` type value, exercising `header_type_mismatch`. The fixture deliberately carries
  no field semantics beyond shape, per section 5.

**NOT VERIFIED / NOT RUN:** any parser execution, Paperless consumption, signature
validation, XSD validation, AgID normative text, gestore field variants, the
header/`tipo` mapping vocabulary, target-image availability of defusedxml or any XSD
validator library, and the expired-certificate fixture technique.
