# Hardware profiles

**Status:** Researched (WF-12, issue #75). **Evidence:** no machine was contacted for this
document. Every figure carries a source class:

- **SUPPLIED** - operator brief, 2026-12-10.
- **RECORDED** - measured in a prior authorised session and documented in this repository.
- **PUBLISHED** - vendor or JEDEC specification.
- **ESTIMATE** - derived from the above; treat as a planning number, not a measurement.
- **NOT VERIFIED** - not in evidence.

## Profile A: APT workstation

| Item | Figure | Class |
|---|---|---|
| Machine / CPU | Lenovo ThinkCentre M70q Gen 4; Intel Core i5-13400T, 10 cores / 16 threads | SUPPLIED |
| GPU | Intel UHD Graphics 730, shared system RAM, no dedicated VRAM | SUPPLIED |
| RAM | 16 GB DDR4-3200, single-channel, one DIMM in use | SUPPLIED |
| OS / sandbox | Windows 11 Pro; Docker in WSL2 capped at 6 GB RAM; 4 GB swap | SUPPLIED |
| Internal storage | WD SN740 512 GB NVMe; about 313 GiB free on the Windows volume | SUPPLIED |
| External storage | 1 TB USB, used for existing Dropbox data | SUPPLIED |
| Actual WSL2 CPU count, thermals, sustained clocks | Unknown | NOT VERIFIED |
| Measured OCR/LLM/ASR throughput on this machine | Unknown; no benchmark in evidence | NOT VERIFIED |

**Effective container budget (ESTIMATE).** The hard limit today is the 6 GB WSL2 cap, not the
16 GB of physical RAM (SUPPLIED). A workable split inside 6 GB: PostgreSQL+pgvector 1-1.5 GB,
embedding service 0.5-1 GB, classifier/worker 1-2 GB, one OCR worker about 1.5-2 GB; two heavy
workers will contend or swap into the 4 GB swap (ESTIMATE). Reserve roughly 2 logical threads
for Windows and cap background containers at about 8-12 threads (ESTIMATE; the exact WSL2
allocation is NOT VERIFIED).

**Single-channel penalty (formula PUBLISHED, figures ESTIMATE).** DDR4-3200 single-channel
peak bandwidth is 3200 MT/s x 8 B = **25.6 GB/s**; achievable at 70-85% is about 18-22 GB/s.
Matched dual-channel doubles the peak to **51.2 GB/s** (about 36-44 GB/s effective). CPU LLM
decode is memory-bandwidth bound, so an upper bound is bandwidth divided by weight bytes per
token: a 7B Q4 model at about 4 GB implies at most roughly 6 tok/s, realistically 3-5 tok/s at
batch 1; a 3B Q4 at about 2 GB implies roughly 6-10 tok/s (both ESTIMATE, not measurements).
Parallel page workers share the same 25.6 GB/s. The UHD 730 shares this same single channel, so
iGPU inference competes with CPU and RAM (PUBLISHED shared-memory design; throughput NOT
VERIFIED).

**Storage budget (ESTIMATE from the SUPPLIED 313 GiB free).** Keep an 80-100 GiB floor on the
Windows volume for the OS, pagefile and Docker VHDX growth, leaving about 213-233 GiB
allocatable: model cache 80-120 GiB, corpus plus indexes plus pgvector 60-100 GiB,
Docker/VHDX headroom 30-50 GiB. The 1 TB USB Dropbox volume is archive and transfer only:
never the hot model cache, the database, or the authoritative corpus (ESTIMATE: USB latency,
disconnects, sync contention).

| Upgrade | Unlocks | Does not unlock |
|---|---|---|
| 32 GB dual-channel (2 x 16 GB matched) | About 2x bandwidth (ESTIMATE); WSL2 raised to 10-12 GB (ESTIMATE); one 7-8B Q4 model plus embeddings plus one OCR worker resident; two small CPU workers | CUDA, dedicated VRAM, any gain from capacity alone |
| 64 GB dual-channel (2 x 32 GB) | Same bandwidth as 32 GB dual (ESTIMATE); WSL2 at 12-16 GB (ESTIMATE); a 13-14B Q4 model or several models resident, larger batch and index in RAM | Higher tokens/s than 32 GB dual; any acceleration beyond the UHD 730 |

A single 32 GB DIMM keeps single-channel bandwidth (PUBLISHED JEDEC channel rule): capacity
alone does not fix decode speed.

**Profile A can never:** run CUDA/MIG workloads; guarantee realtime large-VLM or large-ASR
latency; act as a 24/7 multi-user server (Windows update and reboot cycles, WSL2 lifecycle);
hold model, corpus and database hot on the Dropbox USB volume.

## Profile B: homelab Proxmox host

Recorded evidence only, from `docs/proxmox/host-optimization-audit.md`,
`memory-and-swap-policy.md`, `docker-inventory.md`, `service-dependency-graph.md`,
`benchmark-plan.md`, `large-guest-backups.md`, `backup-inventory.md` and
`compatibility-matrix.md`. Sanitized: no private addresses, hostnames or guest ids.

| Item | Recorded figure | Class / status |
|---|---|---|
| Platform | AOOSTAR WTR Pro; Proxmox VE 9.3.1, kernel 7.0.14-30-pve | RECORDED, PASS (audit) |
| CPU | AMD Ryzen 7 5825U, 8 cores / 16 threads, Zen 3; scaling about 62% of nominal, boost on | RECORDED, PASS |
| RAM | 62 GiB total (MemTotal 62.22 GiB, 2026-12-10 sample) | RECORDED, PASS, single sample |
| GPU | Radeon iGPU bound to the host (`amdgpu`); **no PCI passthrough in any guest config**, so no guest has a GPU | RECORDED, PASS |
| System storage | One 1 TB NVMe holds everything; volume group 952.87 GiB with 8.00 GiB free; thin pool 816.21 GiB at 75.02% in the audit, 81.95% on 2026-12-08; current value NOT VERIFIED | RECORDED |
| Bulk storage | 4 x 14 TB HDDs passed to the NAS VM (raidz2, ONLINE, scrub 2026-11-29, 0 errors); PBS datastore is a 2 TiB-quota NFS dataset on that pool, about 253 GiB / 12% deduplicated content (15.64% by filesystem accounting, a different quantity) | RECORDED, PASS |
| Guests | 2 VMs plus containers running; 12 in the audit, 13 in the dated 2026-12-10 sample (counts differ by time, not reconciled) | RECORDED |
| Docker guest | 16 running containers, about 890 MiB total in the snapshot, each under 2% CPU, no CPU limits, one 64 MiB memory limit (`docker-inventory.md`) | RECORDED, PASS, point in time |

**Recorded load (2026-12-10 samples).** Configured guest RAM sums to 99.42 GiB, 159.8% of
physical RAM; resident 54.23 GiB plus swapped 15.03 GiB is 69.26 GiB of demand before host
services; the 16 GiB swap is 99.99% full; MemAvailable 16.83 GiB; load average 8.42/7.51/7.77
on 16 CPUs; memory PSI `some/full` 0.00 at sample with 2.36 h of cumulative full stalls since
boot; CPU PSI about 2.5%; no OOM kills in 14 days (audit). The largest guest class is the
agent-pool container (37.60 GiB configured, 28.30 GiB resident, 10.20 GiB swapped). One large
guest is recorded at 237 GiB virtual disk, about 96% used (`large-guest-backups.md`). Two thin
volumes and several guests exceed 97% of their own size (RECORDED): guest-filesystem pressure,
distinct from pool pressure.

**Unknown / NOT VERIFIED:** CPU temperatures (no lm-sensors installed in the audit); power
draw; NVMe model and SMART state for the system disk in the listed docs; TrueNAS ARC size
inside the NAS VM; per-guest peak time series and coincident peaks; guest-internal pressure
beyond samples; I/O latency percentiles; restore tests (**NOT RUN** - zero restore entries, no
verify job, per `backup-inventory.md`); benchmarks S1-S8 in `benchmark-plan.md` (**NOT RUN** as
evidence, plan only). One passed-through HDD shows a rising cumulative UDMA CRC error count
(recorded 7411 -> 7485 -> 7570 across Dec 2026) with interrupted self-tests: a recorded
hardware fault, cause NOT VERIFIED.

**Profile B can never, on recorded evidence:** give any guest GPU acceleration without a
separate passthrough change (the iGPU is host-bound); promise spare capacity, because
configured RAM already exceeds physical RAM and swap is full at rest; provide an independent
restore path by itself (the PBS datastore, the NAS VM and the guests share one node and one
pool, a circular recovery graph per `backup-inventory.md`); claim thermal, power or latency
SLAs (NOT VERIFIED).

## Profile C: future profiles (targets, not measurements)

| Profile | Minimum target | Suitable for | Must never be assumed to do |
|---|---|---|---|
| Linux CPU-only VM (ESTIMATE target) | 4 vCPU with AVX2, 8-16 GB RAM, 100 GB NVMe | Embeddings, small classifiers, API-backed classification | Interactive large-VLM OCR, large local LLM chat, realtime large ASR |
| Intel-accelerated inference (ESTIMATE target) | 6+ cores, 16 GB dual-channel (32 GB preferred), UHD/Iris Xe/Arc iGPU with a supported OpenVINO/driver path, 200 GB NVMe | OCR encoders, ASR encoding, small vision models offloaded from CPU | CUDA compatibility; performance independent of driver and operator support (NOT VERIFIED per platform) |
| Dedicated GPU worker (ESTIMATE target) | 8 GB VRAM (12 GB preferred), 6-8 CPU cores, 32 GB RAM, NVMe model store of at least 200 GB | Batch layout OCR, VLM page understanding, large ASR | Presence on Profiles A or B; VRAM per concurrent model is a hard budget, and power/thermal design is a separate approval |
| Customer on-premises (ESTIMATE target) | 8 cores, 32 GB RAM, 500 GB NVMe, GPU optional; offline/signed image install, no telemetry or cloud dependency, documented backup/restore | The generic stack as a product | Internet egress, admin rights, a stable public address, hardware homogeneity |
| Authorised European cloud (ESTIMATE target) | 8 vCPU, 32 GB RAM, encrypted disks in an EU region under a DPA, optional 16 GB-class GPU for batch OCR/ASR, egress and idle-cost controls | Batch OCR/ASR overflow | Permission for data to leave the contracted region or provider; free or instant burst capacity |

## Minimum profile per use case, and non-goals

| Use case | Minimum (ESTIMATE target, derived from A/B evidence) | Rationale |
|---|---|---|
| OCR batch | 8 cores, 16 GB RAM, about 100 GB free NVMe; GPU/Intel preferred, CPU-only acceptable overnight | Bandwidth- and capacity-bound. Profile A at 16 GB single-channel is the floor; 32 GB dual-channel preferred |
| Interactive classification | 4 cores, 8 GB container RAM, a small local classifier or an API model | Profile A today (6 GB WSL2 cap) suffices for small models with contention (ESTIMATE). Profile B has no free RAM without right-sizing (RECORDED) |
| ASR | 6 cores, 8 GB RAM for small/medium CPU batch; a GPU/Intel worker for large or realtime | No ASR throughput is RECORDED or SUPPLIED on A or B, so every figure here is NOT VERIFIED |

**Non-goals for every profile:** training or fine-tuning large models on A or B; realtime
guarantees on CPU-only profiles; using Dropbox/USB or NFS shares as the hot corpus, model
cache or sole backup; GPU passthrough on Profile B without a separate approved change;
treating configured RAM ceilings as available capacity; and claiming any throughput, thermal,
power or restore figure for A or B beyond the labelled evidence above.
