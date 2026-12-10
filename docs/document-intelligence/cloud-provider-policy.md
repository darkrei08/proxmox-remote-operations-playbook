# Cloud provider policy: local-first, provider-extensible, cloud disabled in V0

**Status:** Decided (WF-11, issue #74, operator decision 2026-12-10). **Evidence:** `PASS`
for the five cloud surfaces existing (Phase 3 audit, HTTP 200 on official pages) and for the
local path being complete (WF-02/WF-03/WF-06); **NOT RUN:** no cloud provider was contacted,
no account created, nothing purchased.

## Decision

**Local-first, not local-only forever.** Local processing is the only enabled execution path
in V0 for every tenant. The architecture defines stable provider interfaces so a future cloud
adapter is an addition behind an interface, never a redesign - and no cloud adapter is
implemented or activated in V0 unless a concrete architectural requirement justifies it.

Provider interfaces to keep stable (each with a local implementation in V0):

| Capability | Local V0 implementation | Future adapter candidates (spec only) |
|---|---|---|
| OCR and document parsing | OCRmyPDF+Tesseract baseline, flobernd benchmark path (WF-16 gates) | Google Cloud Vision, Document AI |
| LLM / VLM inference | llama.cpp server (WF-06 pins), Ollama-compatible endpoint shape | Gemini, Vertex AI, OpenAI-compatible endpoints |
| Embeddings | Local embedder behind the backend `/embeddings` API (WF-06) | Vertex AI embeddings, hosted OpenAI-compatible |
| Audio transcription | Provisional whisper.cpp default, benchmark-gated, not deployed in V0 (WF-10/WF-16) | Cloud speech-to-text |
| Structured information extraction | Local LLM + JSON-schema/grammar enforcement with span validation (WF-06) | Gemini/Vertex structured extraction |

Google Workspace and Google Cloud are separate questions and stay separate: an existing
Google Workspace subscription is a potential institutional resource to evaluate later; it is
**not** assumed to include Google Cloud API entitlements, billing, or data-processing terms.
Paperless' one native cloud path, Azure Remote OCR (WF-02: opt-in, score 20, off by default),
falls under this policy like any other adapter: disabled in V0, institutional denial below
applies.

## Deployment-specific policies

| Deployment | Policy |
|---|---|
| Personal homelab | Local processing enabled by default. A future cloud adapter may be explicitly authorised by the operator, per provider, per capability - never by a global toggle |
| Second Brain / Media Distillation | Provider contracts are shared (WF-15 consumption), so local, hybrid and cloud processing profiles can be supported later without duplicating integrations. Until then their V0 paths are local (WF-09 Tier T, WF-10 contracts-only) |
| APT institutional | **Local processing only in V0, fail-closed.** Cloud denial is enforced at three levels simultaneously: configuration schema (the institutional boundary class cannot express an enabled cloud provider), runtime (no adapter code path is reachable), and network policy (no egress route to provider endpoints). Any future cloud use requires separate institutional authorisation, contractual verification, a data-protection review, and an explicit revision of this policy. None of those exist today |

## Mandatory safeguards (all deployments, all future adapters)

1. **No automatic fallback** from local processing to a cloud provider, ever. A local failure
   quarantines (WF-04/WF-05 states); it does not reroute bytes off the machine.
2. **No silent external transmission** of documents or derived content (embeddings, prompts,
   transcripts included). Every external call is an explicit, logged provider decision.
3. **No shared credentials across environments.** Homelab, Second Brain, Media Distillation
   and any future institutional deployment hold separate credentials; the WF-13 boundary is
   also a credential boundary.
4. **Explicit capabilities, residency and cost controls** per provider before first use:
   what leaves the machine, to which region, retained how long, used for training or not,
   and the cost shape per page/minute. No statement, no adapter.
5. **No purchases** of subscriptions, API credits or licences without explicit authorisation
   (carried from the WF-14 provisional policy). A provider that requires spend to evaluate
   stays unevaluated.
6. **Audit** of provider selection and processing decisions: which provider processed which
   document version is provenance (WF-07 transforms), retained beside Paperless.
7. **Institutional workloads fail closed**: any doubt about authorisation, residency or
   egress state stops processing locally; it never degrades to "send it anyway".

## Offline invariant

V0 must remain fully operational with **no internet connectivity** after dependencies and
models have been provisioned: ingestion, OCR, parsing, manifests/hashes, local inference,
connector sync inside the personal boundary, and backup/restore all work offline. An update
check, however benign, is the only permitted network dependency, it is never on the
processing path, and it must never block, delay or presuppose network access for processing:
a failed or absent update check changes nothing about a document run. This is also the restricted-egress deployment profile WF-16 requires.

## Alternatives weighed

| Alternative | Verdict | Reason |
|---|---|---|
| Local-only forever, no provider interfaces | Rejected | Precludes legitimate future reuse across the operator's projects; the interfaces cost nothing in V0 because every one already has a local implementation |
| Adopted option: local enabled, interfaces stable, adapters spec-only | **Chosen** | Satisfies the no-mandatory-cloud requirement today and the reusability requirement tomorrow; matches WF-14's "behind explicit adapters" |
| Personal tenant cloud-enabled now, institutional denied | Rejected for now | Nothing in V0 needs it (WF-02/WF-03/WF-06 local paths are complete); enabling it now would spend the audit, residency and cost-review budget before the WF-13 boundary exists in running form |
| Paperless Azure Remote OCR on for quality | Rejected | It is a silent egress path inside the DMS (WF-02), exactly the failure mode safeguard 1 forbids, and the local OCR benchmark has not run yet (WF-16) |

## Consequences

- Implementation tickets (WF-16 roadmap) must not add a cloud dependency, an egress rule, or
  a provider SDK to V0. The Azure Remote OCR workflow action stays disabled; flobernd's
  `vl-remote` mode (a vLLM sidecar) is a local-mode question for WF-05, not a cloud path.
- The institutional deployment profile (WF-13) inherits the three-level denial verbatim; a
  future policy revision is a new decision record, not a config change.
- Provider-interface conformance is testable offline: every interface must have its local
  implementation exercised by the synthetic-fixture suite with the network disabled.
