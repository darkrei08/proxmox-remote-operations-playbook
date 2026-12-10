# Local inference: runtime and model selection per hardware profile

**Status:** Researched (WF-06, issue #69). **Evidence:** model existence, licence and
parameter counts are `PASS` at pinned Hugging Face revisions (read 2026-12-10). **NOT RUN:**
every throughput, latency and resident-memory figure below is `ESTIMATE` or `PUBLISHED`,
never measured. Nothing was downloaded, installed or executed.

Profiles and budgets come from [hardware profiles](hardware-profiles.md): Profile A is the
APT workstation (WSL2 capped at 6 GB, single-channel DDR4-3200 at 25.6 GB/s peak), Profile B
is the contended homelab host with no GPU in any guest, Profile C entries are targets.

## Runtime assessment

| Runtime | Licence | Verdict |
|---|---|---|
| llama.cpp | MIT | **Primary.** GGUF, CPU-first, OpenAI-compatible server with embedding support; grammar-constrained JSON gives schema enforcement without extra services. A pinned GGUF file (by SHA) is the reproducible artifact identity |
| Ollama | MIT | Acceptable alternative, not primary: the same GGUF models behind an OpenAI-compatible API, but model identity is a tag rather than a digest-pinned file under our control, and pooling/context/quant control is thinner. Plugin wiring note: the WF-03 metadata engines expect an Ollama/OpenAI-compatible endpoint, so llama.cpp is the intended server behind them - **NOT RUN**, to be proven in the benchmark |
| LocalAI | MIT | Rejected: a multi-backend gateway adds a resident service and configuration surface that llama.cpp plus ONNX Runtime do not need. Revisit only if the model-type count grows |
| ONNX Runtime | MIT | **Chosen for encoders** (GLiNER, BERT-style embedders): small, embeddable, no server required |
| OpenVINO + Optimum Intel | Apache-2.0 | See the Intel verdict below: not a primary path on Profile A |
| vLLM | Apache-2.0 | Not usable on Profile A (Intel iGPU, no CUDA/ROCm path) or Profile B (no guest GPU). Justified only on a Profile C GPU worker |
| Unsloth | Apache-2.0 | Not adopted: it is fine-tuning tooling. Justified only if the evaluation below shows persistent systematic failures (for example Italian field formats) that prompting plus schema constraints do not fix, with a labelled synthetic training set, a held-out gain, and training run outside Profiles A/B. No such evidence exists yet: need NOT VERIFIED |
| Strata | MIT | Excluded: a desktop application, not a headless runtime service |

Grounded extraction: use the LLM behind Instructor/Outlines-style JSON-schema enforcement (or
llama.cpp grammar), then LangExtract-pattern span grounding validated locally - a returned
span must be an exact substring of its backend segment (page+bbox from the backend parser
normalisation), otherwise it is rejected, not scored correct. Note that Instructor, Outlines
and LangExtract have no rows in the licence register yet; adding them is a WF-15/WF-14
follow-up, not assumed here.

## Quantisation ladder, stated honestly

PUBLISHED (third-party, Llama-3-8B, not Qwen): Q8_0 perplexity +0.02%, Q4_K_M +2.8%; generic
reports place Q4_K_M within roughly 1-3% of FP16 on benchmarks. **NOT VERIFIED for Qwen3-4B on
Italian document extraction.** The ladder must be proven on the evaluation set below, with the
gate: Q4 must stay within 2 F1 points of Q8 per task, otherwise Q8 (or a smaller model) wins.

File-size estimates used below: params x bits/8 (Q8_0 about 1.06 B/param including scales,
Q4_K_M about 0.61 B/param).

## Selection per profile

Resident memory means weights plus KV/runtime overhead at batch 1 and short context (backend
segments are about 1200 characters). All ESTIMATE unless marked PUBLISHED.

| Profile | Task | Runtime | Model (pinned id) | Quant | Est. resident | Fallback when memory is insufficient |
|---|---|---|---|---|---|---|
| A | Embeddings behind the backend `/embeddings` API | llama.cpp server | `Qwen/Qwen3-Embedding-0.6B` @ `97b0c61` (apache-2.0, ungated, 0.596B params, 1024-dim, 100+ languages: card PASS) | Q8_0 GGUF, about 0.64 GB file | 0.8-1.1 GB | `BAAI/bge-m3` @ `5617a9f` (MIT, ONNX files present) via ONNX Runtime. Switching embedder means a full re-index: the vector spaces are incompatible |
| A | Classification | llama.cpp, loaded on demand and unloaded after the batch | `Qwen/Qwen3-4B-Instruct-2507` @ `cdbee75` (apache-2.0 with a LICENSE file, ungated, 4.02B params) | Q4_K_M, about 2.5 GB file | 3.0-3.8 GB at 8k context | An embedding-centroid classifier over the already-resident embedder (no LLM load), plus a rules/FTS threshold stage from Paperless workflows |
| A | Structured field extraction | llama.cpp grammar/schema plus local span validation | same 4B @ `cdbee75` | Q4_K_M | 3.0-3.8 GB (the same single load as classification; never co-resident with a second LLM) | Per-field GLiNER plus regex/date/amount parsers; or queue to an off-peak window; a short-context 4k retry before any swap |
| A | Zero-shot NER | ONNX Runtime, in-process | `urchade/gliner_multi-v2.1` @ `443d26d` (apache-2.0, ungated, multilingual card, 0.289B params) | ONNX FP32-to-INT8 export, about 0.3 GB file | 0.4-0.7 GB | An LLM extraction pass when the 4B is already loaded, or defer NER to batch |
| A | Multimodal page understanding | none on A | `Qwen/Qwen3-VL-4B-Instruct` @ `ebb281e` (apache-2.0 card tag, 4.44B params) - **deferred** | Q4 GGUF plus mmproj | over 3.5 GB plus the vision tower: does not fit alongside anything else | The backend parser path (Docling-class, WF-05) over the stored original; a VLM only on a Profile C GPU worker or a policy-gated adapter |
| B | All of the above | Same stack, with a hard memory cap on the inference guest/container | Same pins | Q4_K_M by default; Q8_0 for the 4B only inside a dedicated about 6 GB cap, off-peak | Q4: 3.0-3.8 GB; Q8: 4.8-5.5 GB | The Profile A fallbacks, plus refusing or deferring jobs below a MemAvailable floor. RECORDED host state: 16.83 GiB MemAvailable in one sample, swap 99.99% full, configured RAM 159.8% of physical. B is a batch/overflow worker, never the interactive path |
| C (CPU VM target) | Embed, NER, classify, extract, sequentially | llama.cpp + ONNX Runtime | Embedder 0.6B Q8 + GLiNER + 4B Q4 | as Profile A | 1-4 GB per load | Centroid classifier |
| C (Intel-accelerated target) | Encoders only | OpenVINO optional | Encoder models | INT8/FP16 IR | NOT VERIFIED per platform | ONNX Runtime on CPU |
| C (GPU worker target) | Batch LLM/VLM/ASR | vLLM justified here | Qwen3-8B class / Qwen3-VL-8B | FP8/Q8 | VRAM-bound, NOT VERIFIED | llama.cpp on CPU |

All model licences above are per-checkpoint card readings at the pinned revision; no
family-wide Qwen licence is assumed (the Qwen4 repository has no `LICENSE` file, and the
Qwen3-VL-4B card carries the apache-2.0 tag without a licence file in the repo listing, so
its card and file hashes must be pinned per checkpoint before use).

### Profile A envelope: serialization schedule, and what is still unproven

The naive co-resident sum does **not** fit: PostgreSQL+pgvector 1-1.5 GB + embedder
0.8-1.1 GB + GLiNER 0.4-0.7 GB + 4B at Q4_K_M 3.0-3.8 GB reaches about 7.1 GB against the
6 GB WSL2 cap. The fit therefore depends on an explicit **one-heavy-worker-at-a-time**
schedule, stated here as a requirement on any implementation:

| Phase | Resident besides PostgreSQL+pgvector (max 1.5 GB) | Worst-case total | Headroom in 6 GB |
|---|---|---|---|
| Embed + NER (steady state) | embedder 1.1 GB + GLiNER 0.7 GB | 3.3 GB | 2.7 GB |
| Classify / extract batch | 4B at Q4_K_M 3.8 GB, with the embedding server and GLiNER **unloaded** | 5.3 GB | 0.7 GB |
| OCR (Paperless + flobernd PaddleOCR worker) | NOT VERIFIED - no figure for flobernd; the only published PaddleOCR peak in evidence is lucaperl's about 4.3 GiB/page on different hardware | unproven | unproven |

Consequences that follow and are not optional:

1. The embedding server must be stoppable and unloadable during an LLM batch; classification
   and extraction are batch-and-unload jobs, never a second permanently resident LLM.
2. **Paperless itself and its OCR worker are not budgeted in the 6 GB envelope at all** (WF-03
   puts OCR inside the Paperless container). Until the OCR worker's peak is measured, the
   Profile A fit for the whole stack is **unproven**, and the OCR phase must be memory-capped
   and queued so it never overlaps an LLM batch.
3. The WF-03 backend re-parse (Docling/PaddleOCR over the stored original) would be a second
   parse of the same originals competing for the same single-channel memory bus. It is
   justified only for document classes that need layout (WF-05 decides), not as the default
   path for every document.

## Intel iGPU verdict (Profile A)

**Not worth it as a primary path. CPU-only ONNX Runtime for encoders, llama.cpp on CPU for the
LLM.**

1. The UHD 730 shares the same single DDR4 channel: 25.6 GB/s peak, about 18-22 GB/s achievable
   (PUBLISHED formula, ESTIMATE effective; hardware profiles). LLM decode is
   bandwidth-bound - a 7B Q4 implies at most roughly 6 tok/s, realistically 3-5 tok/s at batch
   1 (ESTIMATE) - and the iGPU reads the same weights over the identical bus. It cannot raise
   the ceiling; it can only contend with CPU, PostgreSQL and OCR for it.
2. The plausible iGPU win is compute-bound encoder work, but at 0.3-0.6B parameters those
   models are already small resident jobs (0.4-1.1 GB, ESTIMATE above); the bottleneck is
   conversion and packing overhead, not FLOPs.
3. WSL2 iGPU exposure and sustained driver behaviour on this machine are NOT VERIFIED.
   OpenVINO plus Optimum Intel (Apache-2.0, licence register PASS) adds model-conversion and
   device-management surface for an unmeasured gain.
4. Revisit only on a Profile C Intel target (dual-channel, supported driver), gated by the
   evaluation harness: same ONNX graph, CPU versus GPU device, adopted only if end-to-end
   (including host-device transfer) improves by at least 30% with no RSS regression. That
   threshold is a proposal, not a measurement.

## Fixed evaluation set design (no real documents)

- **Size and composition:** 240 synthetic documents (generated text plus rendered PDF/image
  pages), 8 types x 30: invoice, receipt, letter, contract, form, report, memo, certificate.
  15 Italian and 15 English per type. 1-3 pages each; born-digital text plus scanned-style
  renders.
- **Labels per document:** document class; 6-10 fields (date, amount, synthetic party names,
  synthetic document number, deadline) with normalised ground truth; NER spans (party,
  organisation, date, amount, place) with exact character offsets into the source segment;
  page+bbox provenance where the parser path is exercised.
- **Retrieval subset:** 50 queries (25 IT, 25 EN, including cross-lingual IT-question /
  EN-document pairs) with known relevant synthetic segments.
- **Split:** 180 dev (prompt/schema iteration) plus 60 held-out (adoption gate only, never
  tuned on). The set is frozen by a SHA-256 manifest before any model run.
- **Metrics:** classification macro-F1 and per-class F1; field extraction exact-match F1 per
  field after normalisation; NER span F1 per type; grounded-span validity rate (exact
  substring share); schema-valid JSON rate; retrieval recall@10; latency p50/p95 per document;
  peak RSS per container (cgroup peak); cold-load time.

**Proposed adoption gate** (a proposal to ratify before the first run, not a result):
classification macro-F1 >= 0.90, per-class >= 0.80, Italian and English each >= 0.85; field
F1 >= 0.85 overall with date/amount >= 0.90 and hallucinated-field rate <= 2%; grounded
validity >= 98% (the remainder is rejected, counted neither correct nor hallucinated);
NER F1 >= 0.70 overall and >= 0.60 per type; schema-valid >= 99.5% (fallbacks count as
failures); recall@10 >= 0.90; quantisation gate Q4_K_M within 2 F1 points of Q8_0 per task;
memory gate within the Profile A envelope above (embedder+GLiNER at most 1.8 GB co-resident,
the 4B load at most 4 GB alone). Latency is record-only on the first run - no baseline
exists - and a p95 budget is set from that baseline before adoption, labelled ESTIMATE until
measured.

## NOT VERIFIED / NOT RUN

- **NOT RUN:** all throughput, latency, tok/s, wattage and peak-RSS figures on Profiles A, B
  and C; any model download or container start; Ollama/LocalAI/vLLM/OpenVINO execution; the
  GLiNER ONNX export; Qwen3-VL GGUF/mmproj fit; the llama.cpp endpoint wiring behind the
  WF-03 plugins.
- **NOT VERIFIED:** Italian-language accuracy of any candidate (the Qwen3-Embedding-0.6B
  multilingual MTEB figure of 64.33 against BGE-M3's 59.56 is PUBLISHED on its card, but no
  Italian slice was measured); the Q4/Q8 accuracy delta for Qwen3-4B on extraction; the WSL2
  iGPU driver path; Profile B memory bandwidth; the flobernd PaddleOCR worker peak memory;
  any post-2026-12-10 release superseding the pins above.
