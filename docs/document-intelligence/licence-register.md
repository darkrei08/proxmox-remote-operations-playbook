# Licence register: Document Intelligence Stack candidates

**Status:** Researched (WF-14, issue #77). **Evidence:** `PASS` per row means the licence was
read at the latest release tag on 2026-12-10 (`gh api repos/{owner}/{repo}/license`, resolved
by reading `LICENSE` where GitHub reports `NOASSERTION`); model weights were checked on their
Hugging Face card and licence file. **NOT VERIFIED** rows say so explicitly.

This register applies [software adoption policy](../proxmox/software-adoption-policy.md) plus
the provisional operator policy of 2026-12-10:

- Prefer permissively licensed components for reusable code and commercially reusable
  scaffolding.
- Allow GPL/AGPL applications as independently deployed services, subject to licence-specific
  obligations and integration review.
- Review application, dependency and model-weight licences independently.
- Evaluate non-OSI model weights individually; downloadable weights do not imply permission
  for commercial use or redistribution.
- Exclude unlicensed repositories from adoption until explicit permission is established.
- Document modification, distribution, network-use and attribution obligations.
- Optional commercial and cloud providers behind explicit adapters only.
- No purchases of subscriptions, API credits or licences.

This is provisional policy, not legal clearance. Unresolved questions are flagged in the
register; a money, distribution or customer consequence goes to a lawyer.

Legends: **PERM** = modify/distribute/network use free, keep copyright and licence, no warranty
(Apache-2.0 also requires NOTICE, marking changes, and grants a patent licence; BSD-3-Clause
also forbids endorsement). **COPYLEFT** = modified distributions must carry the licence and
source; network use alone triggers nothing under GPL, but a source offer under AGPL if
modified. `*` = GitHub SPDX lacks an `only`/`or-later` marker; the ambiguity is recorded, not
guessed. Obligation codes: M modification, D distribution, N network use, A attribution.

## Code

| Repository (latest tag, YYYY-MM) | SPDX | OSI | Verdict | Obligations |
|---|---|---|---|---|
| paperless-ngx/paperless-ngx v3.5.1 2026-11 | GPL-3.0* | yes | ADOPTABLE as a service: copyleft; deploy separately, never merge into permissive scaffolding | D: source + licence; M: copyleft |
| clusterzx/paperless-ai v4.9.3 2026-12 | MIT | yes | ADOPTABLE: PERM | PERM |
| icereed/paperless-gpt v0.31.0 2026-10 | MIT | yes | ADOPTABLE: PERM | PERM |
| lucaperl/paperless-local-ai v0.5.2 2026-10 | MIT (GitHub NOASSERTION, text is MIT) | yes | ADOPTABLE: PERM | PERM |
| flobernd/paperless-paddleocr 0.2.0 2026-11 | MIT | yes | ADOPTABLE: PERM; dependencies NOT VERIFIED | PERM |
| toweosp/paperlessngx-mail-parser v3.5.0 2026-11 | GPL-3.0* | yes | ADOPTABLE: GPL; used in-process as a Paperless plugin (source obligation on the combined image, noted in WF-03); a separate-service deployment avoids the obligation | D: source + licence |
| Exerra/paperless-esig (no release) | none (licence endpoint 404) | no | **BLOCKED**: no licence, no release; all rights reserved | None granted |
| L3tum/doc-worker (no release) | none (404) | no | **BLOCKED**: no licence, no release | None granted |
| mwckr/paperless-ai-classifier (no release) | none (404) | no | **BLOCKED**: no licence, no release | None granted |
| ocrmypdf/OCRmyPDF v17.15.1 2026-12 | MPL-2.0 | yes | ADOPTABLE: weak file-level copyleft | M/D on modified MPL files: source + licence |
| PaddlePaddle/PaddleOCR v3.8.0 2026-12 | Apache-2.0 | yes | ADOPTABLE code: PERM; weight and dependency licences NOT VERIFIED | PERM |
| RapidAI/RapidOCR v3.10.1 2026-12 | Apache-2.0 | yes | ADOPTABLE code: PERM; weights NOT VERIFIED | PERM |
| openvinotoolkit/openvino 2026.5.1 2026-12 | Apache-2.0 | yes | ADOPTABLE: PERM | PERM |
| docling-project/docling v2.157.0 2026-12 | MIT | yes | ADOPTABLE code: PERM; downloaded weights NOT VERIFIED | PERM |
| datalab-to/marker v2.2.1 2026-12 | Apache-2.0 (plain text at tag) | yes | ADOPTABLE code: PERM; weights are a separate row below | PERM |
| datalab-to/surya v0.24.1 2026-12 | Apache-2.0 (plain text at tag) | yes | ADOPTABLE code: PERM; weights NOT VERIFIED | PERM |
| opendatalab/MinerU mineru-4.4.3-released 2026-12 | NOASSERTION (Apache-2.0 plus additional terms) | no | **BENCHMARK-ONLY**: a commercial licence is required above 100M MAU or USD 20M monthly revenue; attribution for third-party online services; automatic termination on breach | A for online services; threshold applicability NOT VERIFIED as legal advice |
| run-llama/liteparse node-v2.23.3 2026-12 | Apache-2.0 | yes | ADOPTABLE: PERM | PERM |
| xberg-io/xberg v1.5.5 2026-11 | MIT (NOASSERTION resolved by text) | yes | ADOPTABLE: PERM; dependencies NOT VERIFIED | PERM |
| microsoft/markitdown v0.1.10 2026-12 | MIT | yes | ADOPTABLE: PERM | PERM |
| microsoft/onnxruntime v1.32.0 2026-11 | MIT | yes | ADOPTABLE: PERM | PERM |
| ggml-org/llama.cpp v1.1.1 2026-12 | MIT | yes | ADOPTABLE code: PERM; weights separate | PERM |
| ollama/ollama v0.40.21 2026-12 | MIT | yes | ADOPTABLE code: PERM; pulled weights NOT VERIFIED | PERM |
| mudler/LocalAI v5.2.0 2026-12 | MIT | yes | ADOPTABLE code: PERM; model gallery licences NOT VERIFIED | PERM |
| vllm-project/vllm v0.35.0 2026-12 | Apache-2.0 | yes | ADOPTABLE: PERM (and unusable without an NVIDIA/AMD GPU; see hardware profiles) | PERM |
| urchade/GLiNER v0.2.30 2026-11 | Apache-2.0 | yes | ADOPTABLE code: PERM; weights NOT VERIFIED | PERM |
| google/langextract v1.7.2 2026-11 | Apache-2.0 | yes | ADOPTABLE: PERM | PERM |
| esig/dss 6.5.1 2026-10 | LGPL-2.1* | yes | ADOPTABLE as a service/library: link, do not merge source into permissive code | D: relinkable; LGPL source for library changes |
| MatthiasValvekens/pyHanko v0.38.2 (tag; no GitHub release) | MIT | yes | ADOPTABLE: PERM at the tagged `LICENSE`; pin the tag | PERM |
| SpamScope/mail-parser 4.15.0 2026-12 | Apache-2.0 | yes | ADOPTABLE: PERM | PERM |
| TeamMsgExtractor/msg-extractor v0.58.3 2026-11 | GPL-3.0* | yes | ADOPTABLE as a service: GPL library; CLI/service only, embedding it relicences the derivative | D: source + licence |
| tiran/defusedxml v0.7.1 2021-03 | PSF-2.0 (NOASSERTION resolved by text) | yes | ADOPTABLE: PERM with notice; also near-dormant since 2021 | D: retain PSF notice |
| ggml-org/whisper.cpp v1.9.6 2026-11 | MIT | yes | ADOPTABLE code: PERM; weights NOT VERIFIED | PERM |
| SYSTRAN/faster-whisper v1.2.1 2025-10 | MIT | yes | ADOPTABLE code: PERM; weights NOT VERIFIED; no release since 2025-10 | PERM |
| m-bain/whisperX v3.8.6 2026-05 | BSD-2-Clause | yes | ADOPTABLE code: PERM; weights and alignment models NOT VERIFIED | PERM |
| pyannote/pyannote-audio 4.2.0 2026-12 | MIT | yes | ADOPTABLE code: PERM; gated weights are a separate row | PERM |
| snakers4/silero-vad v6.3 2026-11 | MIT | yes | ADOPTABLE: PERM; weights NOT VERIFIED | PERM |
| Breakthrough/PySceneDetect v0.7.4 2026-12 | BSD-3-Clause | yes | ADOPTABLE: PERM | PERM |
| yt-dlp/yt-dlp 2026.12.06 2026-12 | Unlicense | no (not OSI, but unrestricted) | ADOPTABLE: public-domain dedication, NOASSERTION resolved by the `LICENSE` text | None |
| qdrant/qdrant v1.20.3 2026-12 | Apache-2.0 | yes | ADOPTABLE: PERM | PERM |
| pgvector/pgvector v0.8.7 (latest tag; no GitHub release) | PostgreSQL (NOASSERTION resolved by text) | yes | ADOPTABLE: PERM with notice | A: retain notice in copies |
| temporalio/temporal v1.32.3 2026-12 | MIT | yes | ADOPTABLE: PERM | PERM |
| restic/restic v0.20.0 2026-11 | BSD-2-Clause | yes | ADOPTABLE: PERM | PERM |
| Agenzia delle Entrate FatturaPA XSD pins (VFPR12 v1.2.3/v1.2.4, VFSM10 v1.0.2/v1.0.3; FIN-03 #274) | UNCLEAR (no licence header in XSDs) | no | **NOT VENDORED**: pin URL+SHA-256 in `scripts/apt/fatturapa_schemas.json`, fetch-at-build into gitignored cache via `fetch_fatturapa_schemas.py` | Settle: AdE written reuse terms; until then no redistribution |
| Agenzia delle Entrate SdI MessaggiTypes XSD pin (MessaggiTypes_v1.1.xsd; FIN-07 #282) | UNCLEAR (no licence header in XSD) | no | **NOT VENDORED**: pin URL+SHA-256 in `scripts/apt/fatturapa_schemas.json`, fetch-at-build into gitignored cache via `fetch_fatturapa_schemas.py` | Settle: AdE written reuse terms; until then no redistribution |

## Model weights (reviewed independently of code)

| Model (Hugging Face) | Licence | OSI | Verdict | Obligations |
|---|---|---|---|---|
| Qwen/Qwen2.5-VL-32B-Instruct, Qwen/Qwen3-32B, Qwen/Qwen3-VL-32B-Instruct (sampled cards) | apache-2.0 from card tags | yes* | ADOPTABLE per checkpoint: the sampled current cards are Apache-2.0 and ungated. *Family-wide NOT VERIFIED: licences are per checkpoint, and `QwenLM/Qwen4` carries no `LICENSE` file in its repository | A: NOTICE/licence; check each checkpoint card and file hashes |
| datalab-to/chandra-ocr-2 | OpenRAIL-M, modified | no | **BENCHMARK-ONLY**: restrictions propagate to derivatives; the exact modified clauses are NOT VERIFIED | N/D: no use outside the restrictions; legal review unresolved |
| lightonai/LightOnOCR (named id) | NOT VERIFIED (API returns 401) | unknown | **BLOCKED** until the intended artifact identity is confirmed. The successor `lightonai/LightOnOCR-2-1B-ocr-soup` is apache-2.0 and ungated (PASS for the successor only) | Confirm artifact identity first |
| ibm-granite/granite-docling-258M | apache-2.0 from card tag | yes* | ADOPTABLE: *weights-versus-code scope NOT VERIFIED | A: PERM-style attribution |
| pyannote/speaker-diarization-community-1 | CC-BY-4.0, gated (`gated: auto`) | no | **BENCHMARK-ONLY**: gated access terms and derivative scope NOT VERIFIED | A: CC-BY attribution; gated access terms |

## Stances adopted by this register

**(a) GPL/AGPL as a separate service: allowed, sandboxed.** No row above is AGPL at its latest
tag. The GPL rows (Paperless-ngx, the mail parser, msg-extractor) and the LGPL DSS stay
independently deployed or linked, never merged into permissive scaffolding. A future AGPL
candidate is treated the same way plus the network-use source-offer trigger for modified,
network-exposed use. Internal unmodified use is not distribution.

**(b) Non-OSI weights: benchmark-only by default.** Downloadability implies nothing. Each
checkpoint needs its card, licence file and SHA pinned, with a clause review: MinerU's
thresholds, Chandra's OpenRAIL restrictions, pyannote's gating. Redistribution and commercial
use stay blocked until recorded per checkpoint. A sampled Apache-2.0 card (Qwen sampled,
granite-docling, the LightOnOCR-2 successor) is the exception pattern, never a family
assumption.

**(c) Replacing a no-licence repository: write clean, in-repo; never copy.** Exerra, L3tum and
mwckr grant no rights, so copying their code, even for internal use, is the risk, and the
absence of a release is itself a maintenance signal. The legitimate path is an implementation
from the functional specification and public behaviour, with a new provenance note, preferring
the permissive alternatives above first (pyHanko MIT, DSS LGPL, SpamScope/mail-parser,
TeamMsgExtractor/msg-extractor, defusedxml). Explicit upstream permission is sought only if
that exact code is required.

## Threat sketch for parsers and signature tooling

Untrusted PDFs, Office files, MSG, XML and ZIP archives reach a parser first: decompression
bombs, XXE and external entities (defusedxml helps only if used everywhere), SSRF through
external DTDs or OLE parts in the DSS/pyHanko paths, and parser differentials, where the
extractor, the OCR engine and the renderer see different text, enabling hidden-text and
prompt-injection smuggling into retrieval. Signature tooling adds trust-chain risk: a valid
signature over an attacker-chosen hash, a weak certificate-validation policy, or timestamp and
revocation gaps all yield false provenance. Isolate parsers (no network, resource limits,
sandbox), hash originals (the backend's existing SHA-256 identity), and treat extracted text as
untrusted data, never as instructions.

## NOT VERIFIED

Licence history and relicensing; CLA/DCO and governance beyond owner type; `only`/`or-later`
for the GPL/LGPL rows; transitive dependencies and downloaded-weight licences for every code
row; the Qwen family beyond the three sampled cards; the LightOnOCR named-id terms (401);
Chandra's modified-OpenRAIL clause deltas; pyannote's gated terms; MinerU threshold
applicability as legal advice. No file was written, no host contacted, and no subscription,
API credit or licence was purchased for this register.
