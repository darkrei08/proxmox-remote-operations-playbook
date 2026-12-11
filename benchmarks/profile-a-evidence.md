# Profile A limits on 16-core host (WSL2 NOT RUN): one-stack 240-doc run (#95)

Date: 2026-12-11. Figure class: **stack-measured** (this run), completing
the 240/240 picture in one stack with Profile A compose limits applied
(NOT a WSL2 Profile A measurement - see Scope label): the #95 full-corpus run
reached 210/240 with-content in ~25 min capped **without** email services
(profile-a limits applied), and the email run consumed 30/30 in 167 s
**with** the email override. This run uses base + profile-a + email
together on all 240 fixtures.

## Scope label (read first)

Profile A compose limits enforced per-container on a 16-core/37 GiB host;
the WSL2 6 GB machine itself was **NOT RUN** - CPU model, memory
bandwidth, and WSL2 overhead differ; the `cpus` caps **do** apply via
compose (they are enforced per-container by Docker, unlike the host
envelope). Host: `Linux 7.0.14-30-pve x86_64`, `nproc` 16, 37 GiB RAM -
a direct Proxmox host, not Profile A. Do not read these figures as a
WSL2 measurement.

## Run method

- Disposable stack, Compose project `paperless-pa`, from
  `stacks/paperless/compose.yaml` + `compose.profile-a.yaml` +
  `compose.email.yaml`, loopback port 18081 (re-checked free via `ss`
  before boot), generated temp secrets (never printed; temp env dir
  removed in cleanup), `createsuperuser --noinput` exit 0, API token
  minted in-container (value never printed/logged), API via `localhost`
  (as in #95/email runs).
- Corpus: `benchmarks/generate_full_corpus.py --check` ->
  `checked 240 documents, 0 mismatches`. All 240 fixtures copied
  **flat** into `stacks/paperless/consume/` (basenames already carry the
  class prefix, hence unique; the consumer does not recurse - #95).
- Boot to login-page 200: 72.9 s from `compose up` start.
- API polled every ~20 s (77 change points recorded) counting documents
  with non-empty `content`, cap 35 min; completion reached at 1550.8 s
  (see below), inside the cap. `docker stats --no-stream` sampled every
  ~22 s during ingestion **for all 5 services together** (65 samples,
  every sample complete: all 5 services present).
- Accuracy: **spot-check only** - CER/WER recomputed for 8 sampled
  documents (1 per class, first manifest entry per class) vs manifest,
  importing `cer`/`wer` from `benchmarks/run_benchmark.py`. Full-corpus
  CER was already measured in the #95 and email runs and is not repeated
  here.

## Rendered limits (compose config, this run)

Rendered by `docker compose config` (exit 0); `mem_limit` is shown
normalized to bytes by Compose and converted to MiB here. Services are
`webserver`, `db`, `broker`, `tika`, `gotenberg`.

| Service | mem_limit (rendered) | mem | cpus (rendered) |
|---|---|---|---|
| webserver | 3221225472 (3072m) | 3072 MiB | 4.0 |
| db | 1073741824 (1024m) | 1024 MiB | 1.0 |
| broker | 268435456 (256m) | 256 MiB | 0.5 |
| tika | 1073741824 (1024m) | 1024 MiB | **none (no cap)** |
| gotenberg | 536870912 (512m) | 512 MiB | **none (no cap)** |

## Budget arithmetic and asymmetry finding

- Limit sum with email: 3072 + 1024 + 256 + 1024 + 512 = **5888 MiB**
  (~5.75 GiB) vs the 6144 MiB (6 GiB) WSL2 cap: **256 MiB headroom**.
  WSL2/Docker overhead is **NOT included** in that arithmetic - the
  256 MiB would have to absorb all host-side overhead, or the WSL2 cap
  must be raised explicitly (operator decision). Limit arithmetic, not
  sampled peaks (below), is what Profile A budgets by.
- **Asymmetry finding:** `compose.profile-a.yaml` caps `cpus` for
  webserver/db/broker (4.0/1.0/0.5, sum 5.5 cores), and
  `compose.email.yaml` adds `mem_limit` for tika (1024m) and gotenberg
  (512m) but **no `cpus` caps**. Tika/Gotenberg are therefore memory-bounded
  but CPU-unbounded within this stack and can take host cores beyond the
  profile-a allocation (sampled gotenberg CPU peak 132.24%, see below).
  This run records the asymmetry; it does not fix it.

## Completion curve (poll-resolution, t from ingestion start)

| t (s) | with-content |
|---|---|
| 3.0 | 0 |
| 305.3 | 48 |
| 608.5 | 92 |
| 893.8 | 139 |
| 1200.7 | 186 |
| 1509.5 | 236 |
| 1550.4 | 240 |

Ingestion completed at **240/240 with-content** at t = 1550.8 s after
ingestion start (poll end reason `240_with_content`, inside the 35 min
poll cap). Final API counts: 240 documents total, 240 with non-empty
`content`, 0 empty-content, 0 missing. Per class, every class is
30/30 matched, 30/30 with-content, 0 empty, 0 missing - including
`email_eml` 30/30, which was entirely missing (30/30) in the #95 run
without the email services ("Error while converting email to PDF:
[Errno 111] Connection refused") and is now present in the same stack
as the other 210 documents.

## Resources: sampled peaks (n=65 stats samples, all 5 services)

| Container | mem_limit | Peak mem (sampled) | Peak CPU% (sampled) |
|---|---|---|---|
| paperless-webserver | 3072 MiB | 813.3 MiB | 160.09% |
| paperless-db | 1024 MiB | 103.9 MiB | 9.50% |
| paperless-broker | 256 MiB | 8.68 MiB | 3.46% |
| paperless-tika | 1024 MiB | 186.3 MiB | 0.28% |
| paperless-gotenberg | 512 MiB | 366.5 MiB | 132.24% |

- Sum of the per-service individual peaks: **1478.68 MiB**. This is an
  upper bound, not a simultaneous load: the five peaks did not occur in
  the same sample (e.g. gotenberg's memory peak was at t = 1112.0 s,
  webserver's at t = 78.1 s).
- **Max simultaneous sum: 1389.58 MiB**, computed per sample from rows
  captured together (all 65 samples complete, all 5 services present;
  the max occurred at t = 78.1 s with webserver 813.3, gotenberg 278.1,
  tika 186.3, db 103.2, broker 8.68 MiB). Peaks are maxima across ~22 s
  `docker stats` samples, not continuous cgroup peaks, and `docker
  stats` CPU% is as reported by Docker (values above 100% = more than
  one host core in use; webserver remained under its 4.0-cpus cap).
- No sampled peak approached its container `mem_limit` in this run
  (largest fraction: gotenberg 366.5/512 MiB). One run on synthetic
  fixtures on an unconstrained host is not a capacity guarantee for the
  WSL2 envelope; the budget constraint is the limit sum above.

## OOM / restart watch: none observed

- `docker inspect` at end, all 5 services: **RestartCount 0,
  OOMKilled false**, status `running` (webserver, db, broker, tika,
  gotenberg).
- Bounded log scan (`docker logs --tail 1000`, counts of
  `memoryerror|OOM|Killed`, case-insensitive): **0/0/0 for every
  service** (webserver 1000 lines scanned - the tail cap; db 69 lines,
  broker 33, tika 9, gotenberg 110 - full logs were shorter). Bounded
  scan only; no claim about lines beyond the tail 1000 for webserver.

## Throughput and wall time

- Ingestion throughput overall: 240 docs / 1550.8 s = **9.29 docs/min**.
- Last-hour phase: the ingest lasted 25.8 min, shorter than one hour, so
  the last-hour window covers the whole run (same 9.29 docs/min). As a
  phase figure, the last 10 min ran at **9.27 docs/min** (148 docs at
  t = 955.1 s -> 240 at t = 1550.4 s) - no late-run slowdown at this
  poll resolution.
- Wall time boot->complete: ~1636 s (~27.3 min) from `compose up` start
  to the 240/240 poll (boot-to-healthy 72.9 s; ingestion start 85.6 s
  into the runner clock; complete at 1550.8 s after ingestion start).
  Runner wall total 1651.2 s including scoring, archive/volume checks,
  and cleanup.

## Archive and volume sizes

- Archive: **90 files** under `media/documents/archive/` in the
  webserver (60 OCR'd scanned documents + 30 email PDFs), and 90
  documents with `archived_file_name` set via the API - consistent.
- Volume sizes after ingestion (`du -sb` in-container): media
  7,061,017 B; data 1,796,944 B; db-data 72,990,429 B.

## Spot-check CER (labeled spot-check: 8 docs, 1 per class, NOT full-corpus)

First manifest entry per class (all `it-01`; the two scanned samples are
the `clean` variant, per-class index 0). Full CER/WER remains as measured
in `full-benchmark-evidence.md` (#95) and `email-evidence.md`.

| Document | Class | CER (spot) | WER (spot) |
|---|---|---|---|
| full-born_digital_pdf-it-01 | born_digital_pdf | 0.0 | 0.0 |
| full-scanned_pdf-it-01 | scanned_pdf | 0.034268 | 0.18 |
| full-scanned_png-it-01 | scanned_png | 0.027356 | 0.14 |
| full-text_txt-it-01 | text_txt | 0.0 | 0.0 |
| full-form_txt-it-01 | form_txt | 0.0 | 0.0 |
| full-table_txt-it-01 | table_txt | 0.0 | 0.0 |
| full-email_eml-it-01 | email_eml | 0.673228 | 0.605634 |
| full-multilingual_txt-it-01 | multilingual_txt | 0.0 | 0.0 |

All 8 sampled documents were present with content. The email CER/WER is
structural, as established in the email run (headers present, body exact,
attachment text absent from `content` by the generator's documented
expected-text choice; WER 0.605634 == 43/71 for every email fixture).

## NOT RUN

- Real WSL2 6 GB host measurement: NOT RUN (host is 16-core/37 GiB; see
  scope label). The 256 MiB limit-sum headroom and the missing
  tika/gotenberg CPU caps are the Profile A risks this run exposes but
  cannot settle.
- Profile B / Profile C: NOT RUN.
- flobernd/paperless-paddleocr comparison: NOT RUN.
- Full-corpus CER/WER recomputation: NOT RUN here by design (spot-check
  only; full figures stand from #95/email runs).
- Real scans / real-world email variety, mail-rule (IMAP) ingestion:
  NOT RUN (synthetic generated fixtures, consume-folder ingestion only).

## Cleanup

Verified: `docker compose down -v` for project `paperless-pa` (exit 0);
the consumer had already removed all 240 copied fixtures from
`consume/` on successful ingestion (0 files removed by cleanup,
`consume/` contains only `.gitkeep`); no `paperless-*` containers
remain; port 18081 free; temp env dir (with generated secrets) removed.
Repository change from this run is only this file; nothing was committed.
