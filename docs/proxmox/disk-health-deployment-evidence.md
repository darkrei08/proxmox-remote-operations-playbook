# Disk-health collector deployment evidence

Status: `DEPLOYED / VERIFIED RUNTIME`. The reviewed collector from
[`scripts/proxmox/disk-health.sh`](../../scripts/proxmox/disk-health.sh) replaced
the older installed copy on the Proxmox host under an explicit operator
authorization (Ticket Gate A, OPS-13/15 deployment). The single manual cycle
exited `1` (alert): the script's designed signal for one real condition, a
`UDMA_CRC` increase against a baseline last written on `2026-12-08`, not a
deployment failure. See [ata3-monitoring-evidence.md](ata3-monitoring-evidence.md)
for the host-monitor background.

Private values (host address, hostname, disk serials, device-to-bay or
device-to-guest mapping, guest IDs) are replaced with aggregates or
placeholders, following [retention-plan.md](retention-plan.md). Results below
are counts and ranges only.

## Provenance

| Item | Value |
|---|---|
| Ticket | Gate A (OPS-13/15 deployment, issues #31/#33, explicit operator authorization) |
| Measurement date | `2026-12-10`, SSH to the host |
| Artifact deployed | `scripts/proxmox/disk-health.sh`, installed as `/usr/local/bin/disk-health.sh`, mode `0755` |
| Artifact checksum | `f4b34983bd07` (first 12 hex chars of SHA-256; host-side `sha256sum` matched the worktree file exactly) |
| Offline gate | `bash tests/disk-health/run.sh` passed before any host contact (25 passed, 0 failed) |
| Redaction | Aggregates only. No private hostname, private IPv4 address, serial, or device mapping is copied |

## Pre-deployment state (read-only checks)

| Check | Observation | Verdict |
|---|---|---|
| Existing `/usr/local/bin/disk-health.sh` | Present, 1292 bytes, SHA-256 prefix `156be8340def`, an older shorter variant without hwmon temperatures, `jq` JSON parsing, `flock`, or the `UNKNOWN` exit-2 path | `PASS` (superseded) |
| `/etc/cron.d/disk-health` | Present, exactly one entry: `17 6 * * * root /usr/local/bin/disk-health.sh` | `PASS` (kept unchanged) |
| systemd timer for disk-health | None found | `PASS` |
| Dependencies | `bash`, `smartctl`, `jq`, `flock`, `logger`, coreutils `sha256sum` all present; no package installed | `PASS` |
| State directory | `/var/lib/disk-health` present with one numeric `.crc` baseline file per ATA disk (4 files, last written `2026-12-08`) | `PASS` (preserved, not deleted) |
| Log | `/var/log/disk-health.log` present, 4 lines from the `2026-12-08` run (4 disks, all media counters `0`) | `PASS` |
| Host load snapshot | Load average about `14.9 / 11.5 / 11.0` (1/5/15 min), memory `50 GiB` used of `62 GiB`, swap almost full. Snapshot only; no host tuning was in scope | `NOT VERIFIED` (recorded, not acted on) |

## Backup and deployment

| Step | Evidence | Verdict |
|---|---|---|
| Backup | Existing script and cron file copied to a dated directory under `/root` on the host (`/root/disk-health-backup-20261210-175344`, mode `700`); backup script checksum matched the pre-deployment host copy | `PASS` |
| Install | Repository script installed to `/usr/local/bin/disk-health.sh` mode `0755` (9161 bytes) via a temporary file moved into place; host `sha256sum` prefix `f4b34983bd07` matched the worktree | `PASS` |
| Cron | Existing `17 6 * * *` entry left untouched; verified exactly one matching entry after install. No entry was added because one was already present | `PASS` |
| State preservation | The state directory and its 4 baseline files were not deleted or reset before the first run with the new script | `PASS` |

## Manual cycle results (aggregate)

One controlled run of `/usr/local/bin/disk-health.sh` on the host.

| Measure | Value |
|---|---|
| Exit code | `1` (alert, per the script's exit-code contract: 0 healthy, 1 alert, 2 unknown, 3 both) |
| ATA devices discovered | 4 |
| Per-disk result lines | 4 SMART lines appended, 0 `UNKNOWN` lines |
| Alert-class counts | CRC growth: 1 disk. Reallocated sectors non-zero: 0. Pending sectors non-zero: 0 |
| CRC detail (aggregate) | The alerting disk grew by `+85` against its `2026-12-08` baseline; the other three were `+0`. The `+85` spans the two days with no collector run, and the resulting absolute counter matches the value already recorded in the earlier evidence timeline |
| Temperatures (single readings for CPU/NVMe, range for HDD) | CPU: `64C` (single reading, `WARN` at the 60C threshold, below the 70C critical threshold). NVMe: `35C` (min=max over its sensors). HDD (SMART attribute 194/190): `34C` to `37C` across the 4 disks |
| hwmon lines | 5 sensor lines appended (CPU, NVMe and other sensors), none `UNKNOWN`, none critical |
| Direct sanity read | `smartctl -H` (read-only) reported `PASSED` for all 4 ATA disks, and a direct `smartctl -A` read matched the log: reallocated `0`, pending `0`, and the same absolute `UDMA_CRC` counter on the alerting disk |
| State after run | 4 `.crc` files present, each a single numeric line; mtimes updated to the run time. Baselines now hold current values, so the next scheduled cycle starts from the post-alert baseline |
| Log after run | Appended: 4 lines became 13 (5 hwmon + 4 disk lines) |
| Syslog alert handoff | One `disk-health` alert line for the CRC growth reached the local journal via `logger`. Delivery beyond the local journal is `NOT VERIFIED` |

The exit `1` is the collector working as designed: it surfaced real CRC growth
on the known suspect link (see [sata-link-recovery-plan.md](sata-link-recovery-plan.md))
that the stale baseline dated `2026-12-08`. Rolling back would have hidden that
signal, so the deployment stands and the alert is recorded here instead.

## Schedule

Daily from `/etc/cron.d/disk-health`, unchanged by this deployment:

```cron
17 6 * * * root /usr/local/bin/disk-health.sh
```

Outputs: one line per disk per run to `/var/log/disk-health.log`, CRC baselines
under `/var/lib/disk-health/`, alerts to syslog.

## Rollback (available, not executed)

The pre-deployment script and cron file are preserved on the host in
`/root/disk-health-backup-20261210-175344` (mode `700`). Rollback is:

```bash
cp -a /root/disk-health-backup-20261210-175344/disk-health.sh /usr/local/bin/disk-health.sh
cp -a /root/disk-health-backup-20261210-175344/disk-health.cron /etc/cron.d/disk-health
```

The `.crc` state files use the same one-number-per-serial format in both
script versions, so rollback leaves the state directory in place; no baseline
reset is needed. This procedure was not executed because no deployment step
failed.

## Verification commands

Run in the worktree before and after the host work:

| Command | Result |
|---|---|
| `bash tests/disk-health/run.sh` | `PASS` (25 passed, 0 failed) |
| Markdown relative-link check from [CONTRIBUTING.md](../../CONTRIBUTING.md) | `PASS` |
| `git diff --check` | `PASS` |
| `bash scripts/checks/privacy-scan.sh docs/proxmox/disk-health-deployment-evidence.md docs/proxmox/README.md` | `PASS` |
| Host: `sha256sum /usr/local/bin/disk-health.sh` | Matched the repository artifact (`f4b34983bd07` prefix) |
| Host: one manual run, exit code | `1` (CRC-growth alert, see above) |
| Host: second manual run (Gate A re-verification, 2026-12-10 19:12) | `0` (all CRC deltas `+0` vs the baselines updated by the first run; log 13 -> 22 lines; CPU 65 C WARN vs 64 C in the first cycle) |
| Host: `ls -l` of state directory and log | 4 state files updated, log appended |

## NOT RUN

| Item | Reason |
|---|---|
| SMART self-test (`smartctl -t short`/`-l selftest`) | Explicitly forbidden by this ticket; read-only checks only |
| End-to-end alert-send test beyond local syslog | No mail or messaging destination is configured for the collector; the `logger` handoff to the local journal was observed, external delivery stays `NOT VERIFIED` |
| Second manual cycle | Done under the explicit Gate A authorization (2026-12-10): verified on the host at 19:12 with exit `0`, all CRC deltas `+0` against the baselines set by the first run, `smartctl -H` PASSED on all disks, state files updated, no new journal ALERT. Independent read-only verification confirmed checksum, cron, log lines, CRC baselines, and the earlier 17:53 ALERT in the journal. Classification: `DEPLOYED + VERIFIED RUNTIME` |
| Bay/LED mapping test | `BLOCKED`: needs the operator at the chassis (unchanged hard gate) |
| Package installs | None needed; all required dependencies were already present |
| `git push`, merge, or tag | Forbidden by this ticket; the branch stays in `DEVELOPMENT` pending explicit merge authorization |
