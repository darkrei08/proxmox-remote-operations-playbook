# OCR / APT / offline-firewall three-point plan (2026-12-12)

Operator-authorized follow-up to map #63 residuals. Three points,
each executed only to the depth its gate allows. Figure classes are
labelled; nothing here claims a production or institutional run.

## Point 1 — OCR: Tesseract baseline re-measured (direct CLI)

Method: regenerated the 8 scanned fixtures (`benchmarks/generate_scanned.py`,
seed 20261210) into a temp dir; PDF fixtures rasterized at 300 dpi with
pymupdf (`pdftoppm` absent on this host); `tesseract 5.5.0`,
languages `ita+eng` (+`osd`), PSM 3, 3 reps per fixture, best-text
scored. This is the **measured-direct-cli** class (#88/#91 lineage),
*not* the Paperless-stack consumer path — the stack figure remains
`benchmarks/stack-ocr-baseline.md` (#91, CER clean 0.018-0.030).

| Fixture | Variant | Lang | Fmt | CER | WER | median s | min s |
|---|---|---|---|---|---|---|---|
| scan-en-clean-1 | clean | en | pdf | 0.089385 | 0.382979 | 1.1728 | 1.0735 |
| scan-it-clean-1 | clean | it | pdf | 0.091716 | 0.360000 | 1.0370 | 0.9548 |
| scan-en-clean-4 | clean | en | png | 0.026706 | 0.148936 | 0.4243 | 0.4057 |
| scan-it-clean-4 | clean | it | png | 0.036036 | 0.240000 | 0.4540 | 0.4105 |
| scan-en-low_contrast-3 | low_contrast | en | pdf | 0.079019 | 0.297872 | 1.2449 | 1.0696 |
| scan-it-low_contrast-3 | low_contrast | it | pdf | 0.093220 | 0.420000 | 1.0406 | 0.9871 |
| scan-en-rotated180-2 | rotated180 | en | pdf | 0.933934 | 1.191489 | 1.1171 | 1.0534 |
| scan-it-rotated180-2 | rotated180 | it | pdf | 0.987842 | 1.120000 | 1.1037 | 0.9606 |

Totals: 8 fixtures x 3 reps, all rc=0; summed median time 7.594 s
(~0.95 s/page median). Cumulative-max child RSS across reps
90-112 MiB class (RUSAGE_CHILDREN, per-process peak not isolated).
Clean-PNG CER mean 0.031; clean-PDF (300 dpi raster) CER ~0.09 —
higher than the #91 stack figure, consistent with a raster/DPI and
PSM difference, not a regression claim.

Rotated180 verdict (unchanged from #91): direct-CLI auto-rotate does
not rescue; OSD (`--psm 0`, `osd` lang) reports Orientation 0 /
Rotate 0 with script misread as Japanese on both fixtures. Any
rotation handling must stay explicit in the stack (OCRmyPDF path),
never assumed from this CLI result.

OCR decision kept: Tesseract `ita+eng` remains the V0 baseline
(compose profile A env `PAPERLESS_OCR_LANGUAGE=ita+eng`,
`PAPERLESS_OCR_MODE=auto`). flobernd/PaddleOCR stays gated behind
baseline + compatibility per WF-03; this sample does not promote it.

## Point 2 — APT: execution plan, gate WF-01 unchanged

Nothing was executed on any institutional workstation and no
PEC/SUAP/SIST endpoint was contacted. The runnable plan is the
committed #212 procedure + #213 starter (both CLOSED as preparation):

1. Resolve WF-01 ownership (downstream repo name/owner) — operator
   decision, blocking; until then `apt-downstream-specification.md`
   section 0 forbids real identifiers/endpoints.
2. On the Profile A workstation (ThinkCentre M70q, WSL2 6 GB cap):
   run the #212 pre-flight (synthetic corpus seed 20261211, disk
   floor 80 GiB, one OCR worker at a time, provenance required).
3. Ingest the 6 synthetic fixtures through the local pipeline only;
   OCR with the Point-1 baseline settings; validate XSD/schema per
   fixture; record per-run evidence (engine/version, timings,
   memory peak, failures) to supersede ESTIMATE bounds.
4. Stop/quarantine on any real-looking identifier (WF-01 gate).

New prerequisite surfaced by Point 1: budget the OCR worker from
measured CLI medians (~1 s/page at 300 dpi direct CLI; stack
consumer timing is the #91 poll-resolution figure, not comparable).
The 6 GB WSL2 split in hardware-profiles.md already reserves
1.5-2 GB for one OCR worker (ESTIMATE class) — consistent.

Execution itself remains separately authorized; this plan does not
authorize it.

## Point 3 — Offline profile #205: host-firewall plan (read-only sample)

Fresh read-only host sample 2026-12-12 (SSH probe, no change):
`pve-firewall` is `disabled/running` (service active, datacenter
firewall not enabled); `nft`/`iptables`/`ufw` binaries present;
no disposable Paperless containers were running at sample time
(stack is on-demand only).

Current boundary (measured PR #222): db/broker on `internal: true`
backend refuse DNS; the webserver is dual-homed (frontend bridge +
backend) and keeps NAT egress (HTTPS 200 by name and IP) because
it also hosts the consumer/OCR worker. Compose alone is not an
egress boundary for that process — stated in
`stacks/paperless/compose.offline-usable.yaml` header.

Proposed host-side closure (NOT applied; needs explicit operator
authorization for a live unit):

Option A (preferred, no scaffold split): nftables egress policy
scoped to the disposable project's bridge/container addresses —
default-drop egress from the webserver container except
db/broker on backend + loopback publish; verify DNS/IP/IPv6 probes
refused while login HTTP 200. Rollback: delete the named table/
chain; re-probe.

Option B (scaffold split): move consumer/OCR to a backend-only
service so only a thin frontend holds the publish; then Compose
`internal: true` is the boundary and no host firewall is needed.
Larger change; own ticket.

Either way: generic-profile verdict stays separate,
`all_nine_refused` is not claimed from this alone, and #205 stays
OPEN until the chosen option is *observed* refused live.
