# Email conversion (opt-in Tika+Gotenberg) + 30-email ingestion proof (#95)

Date: 2026-12-11. Figure class: **stack-measured** (this run). Closes the
`email_eml` failure in `benchmarks/full-benchmark-evidence.md` (30/30
missing, `Error while converting email to PDF: [Errno 111] Connection
refused`); supports #89 for `.eml` originals.

## Compose design

New file `stacks/paperless/compose.email.yaml` (opt-in override; base
`compose.yaml` untouched). Adds two internal-only services (no published
ports) and three env vars on `webserver`:

- `PAPERLESS_TIKA_ENABLED=1`
- `PAPERLESS_TIKA_ENDPOINT=http://tika:9998`
- `PAPERLESS_TIKA_GOTENBERG_ENDPOINT=http://gotenberg:3000` (no route suffix)

Per upstream Paperless-ngx docs/compose, Paperless does **not** use
Gotenberg LibreOffice for `.eml`: it renders email HTML via Gotenberg's
Chromium route and extracts email text via Tika; both services are
required. Sources: <https://docs.paperless-ngx.com/configuration/>
(development docs) and upstream
`docker/compose/docker-compose.postgres-tika.yml`; Gotenberg production
operation: <https://gotenberg.dev/docs/operate/production>.

Runtime finding (first disposable attempt): the Gotenberg 8.38 image
entrypoint is `tini` with default cmd `["gotenberg"]`, so a `command:`
override must start with the `gotenberg` binary or tini fails with
`exec --chromium-disable-javascript=true failed: No such file or
directory` (container restarting 127). The shipped override therefore
uses `command: [gotenberg, --chromium-disable-javascript=true,
--chromium-allow-list=^file:///tmp/.*]`. No 503/timeout was observed, so
`--api-timeout=120s` was not added.

### Pinned digests (verified from the registries 2026-12-10)

| Image | Digest |
|---|---|
| `gotenberg/gotenberg:8.38` | `sha256:36245dca2cd860d7d2b07bb12af29b26efb72e47af7cdd968f8943301c0113b9` |
| `apache/tika:3.3.1.0` | `sha256:90b7fa1dc018434075fce9e1d9b88b1e3d0ea6979d0cf86e116c79a8073ae973` |

Tika 3.3.1.0 is the upstream pin (Tika 4 broke endpoints Paperless
uses). Both are written in `compose.email.yaml` as
`<name>:<tag>@sha256:<digest>`, same pattern as the base stack.

Config rendering (exit 0 both): base+profile-a+email renders with the
three `PAPERLESS_TIKA_*` vars and `mem_limit` 1024m/512m on tika/
gotenberg; base+profile-a without the override renders unchanged (zero
`tika`/`gotenberg` references).

## Run method

- Disposable stack, Compose project `paperless-email`, from
  `compose.yaml` + `compose.profile-a.yaml` + `compose.email.yaml`,
  loopback port 18081 (re-checked free via `ss` before boot), generated
  temp secrets (never printed), `createsuperuser --noinput` exit 0.
  Boot to login-page 200: 67.1 s.
- Corpus: `benchmarks/generate_full_corpus.py --check` ->
  `checked 240 documents, 0 mismatches`. Only the 30 `email_eml`
  fixtures were copied, flat, into `stacks/paperless/consume/` (the
  consumer does not recurse; see #95 evidence).
- API polled every ~15 s counting documents with non-empty `content`:
  1 doc at 15.3 s, 30/30 at 167.3 s (12 polls, inside the 12 min cap).
  `docker stats` sampled every ~5 s during ingestion (24 samples).
- Scoring: per-doc CER/WER vs manifest `expected_text` importing
  `cer`/`wer` from `benchmarks/run_benchmark.py` (whitespace
  normalization identical to #88/#91/#95). Expected text for email is
  body + `"\n"` + attachment text (generator's documented choice).
- API token was minted in-container (DRF `Token` via Django shell):
  `POST /api/token-auth/` returned 403 without a browser CSRF flow in
  this harness. Disposable stack only; token never printed.

## Results (stack-measured): 30/30 consumed

All 30 documents matched by `original_file_name`, all with non-empty
content, 0 empty, 0 missing. Gotenberg access log: 30 requests to
`/forms/chromium/convert/html`, all HTTP 200 (0 x 400/500/503) - the
Chromium email-render route worked for every fixture. Tika container
ran healthy; its log contains only the 8 startup lines (no per-request
lines), so this run does not attribute any extracted text to Tika from
logs - both services are enabled per upstream, and the demonstrable
conversion path here is Gotenberg Chromium.

| Lang | n | mean CER | mean WER |
|---|---|---|---|
| it | 15 | 0.661015 | 0.605634 |
| en | 15 | 0.640883 | 0.605634 |
| overall | 30 | 0.650949 | 0.605634 |

WER note (review ec6d2aea): every email `expected_text` has exactly
71 tokens (body 40 + attachment 31); measured content is headers
(12 tokens) + exact body, so the structural edit is 43/71 = 0.605634
for every document - hence it == en == overall. Per-document CER/WER
dumps were not retained; means above are as reported by the run.

CER ~0.65 is structural, not OCR noise. Sampled content
(`full-email_eml-it-01`) is: rendered header block (`Subject: ...`,
`From: sender@example.test`, `To: recipient@example.test`,
`Attachments: attachment.txt (224 Bytes)`) followed by the exact body
words. The attachment's **text is absent** from `content` (only the
placeholder line above), while `expected_text` includes it by design,
so the generator's documented penalty applies to every fixture. Body
words that are present match exactly in the sample.

## Byte-identical originals (#89 criterion for `.eml`): 30/30

Paperless 3.5.1's document API exposes no top-level `checksum` field
(detail keys verified); the checksum is nested at
`versions[0].checksum`. For `full-email_eml-it-01` that value equals
the host manifest SHA-256
(`9c52ee41...654db6`). For all 30, the stored originals inside the
webserver (`media/documents/originals/NNNNNNN.eml`, named by document
id) were hashed with `sha256sum` and matched the host fixture SHA-256
per document: **30/30 byte-identical**. Archive: 30 PDFs under
`media/documents/archive/` (one per email; `archived_file_name` set,
`mime_type: message/rfc822`).

## Resources (sampled peaks, n=24 samples, host NOT Profile A)

Host: `Linux herdr 7.0.14-30-pve x86_64`, 16 CPUs, 37 GiB RAM - a
direct Proxmox host, not the 6 GB WSL2 Profile A envelope; profile-a
limits were applied but the host is unconstrained.

| Container | `mem_limit` | Peak mem (sampled) |
|---|---|---|
| paperless-webserver | 3072m | 638.8 MiB |
| paperless-gotenberg | 512m | 450.7 MiB |
| paperless-tika | 1024m | 175.2 MiB |
| paperless-db | 1024m | 42.05 MiB |
| paperless-broker | 256m | 7.664 MiB |

Peaks are per-container maxima across ~5 s samples, not simultaneous
cgroup peaks. Gotenberg's sampled peak (450.7 MiB) stayed under its
512m limit in this run; that is one run on synthetic fixtures, not a
capacity guarantee.

## Profile A budget arithmetic (honest flag)

Base profile-a sum: 4352m (~4.25 GiB), leaving ~1.75 GB of the 6 GB cap
for WSL2/Docker overhead. Email adds tika 1024m + gotenberg 512m =
1536m, for a new limit sum of **5888m (~5.75 GiB)**, leaving only
256MiB of the 6 GiB cap (6144MiB). **Email + Profile A does not fit the previous
headroom claim**: running it under the 6 GB cap requires either
raising the WSL2 cap explicitly (operator decision, documented in the
stack README) or accepting that the limits sum alone consumes the
budget. Measured sampled peaks sum to ~1.3 GiB, so headroom exists in
practice on this unconstrained host - but limit arithmetic, not peaks,
is what Profile A budgets by.

## Failures / limitations

- Ingestion failures: **none** (30/30 consumed with content, 0 empty,
  0 missing; no consumer errors in bounded webserver log tail).
- Attachment text is not extracted into document content (placeholder
  line only) - see CER section. Originals and archive PDFs preserve
  the email; attachment *content* extraction is a remaining gap.
- Tika request activity is not visible in its log (startup lines
  only); no claim is made that Tika processed these fixtures.

## NOT RUN

- Mail-rule (IMAP) ingestion and retention: NOT RUN - separate #89
  residual; this run proves consume-folder `.eml` ingestion only.
- Real-world `.eml` variety (HTML bodies, inline images, nested MIME,
  encoded headers): NOT RUN - synthetic generated fixtures only.
- Profile A (6 GB WSL2 envelope) measurement: NOT RUN (host is not
  Profile A; see budget arithmetic above).

## Wall time and cleanup

Runner wall total ~4 min 33 s for the final run (boot 67.1 s;
ingestion poll 167.3 s to 30/30; then scoring, header/archive checks,
cleanup). Three earlier disposable attempts during harness bring-up
(Gotenberg entrypoint command fix, `createsuperuser` env passing,
token minting) were cleaned up the same way and produced no evidence.
Cleanup verified: `docker compose down -v` for project
`paperless-email`; no `paperless-*` containers remain; port 18081
free; temp env dir removed; `stacks/paperless/consume/` contains only
`.gitkeep`; repository changes are only `compose.email.yaml`, the
`README.md` email section, and this file. Nothing was committed.
