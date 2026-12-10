# Independent backup destination alternatives (Ticket E)

- Date: 2026-12-10 (live host clock, this pass)
- Host: `<pve-node>` (PVE 9.3.1; role labels per [CONTRIBUTING.md](../../CONTRIBUTING.md))
- Branch/worktree: `docs/backup-destination-e`, not committed by this ticket
- Method: **read-only everywhere**. Repo evidence first
  ([backup-inventory.md](backup-inventory.md),
  [backup-recovery-preparation.md](backup-recovery-preparation.md),
  [retention-plan.md](retention-plan.md),
  [large-guest-backups.md](large-guest-backups.md),
  [pbs-verification.md](pbs-verification.md) skimmed for destination facts,
  [gate3-readonly-inventory.md](gate3-readonly-inventory.md) OPS-06 findings),
  issues #26 / #83 / #46 read via `gh`, repo-wide `git grep` on HEAD for
  documented alternatives, `~/.ssh/config` host aliases (names only), and
  bounded read-only host probes (`lsblk -d`, `mount` grep, `ls /mnt /media`,
  `df -hP` head, `ls`/`ls -lh`/`du -sh` on backup-named entries under
  `/root`, `ls /opt`). Timeout 30 s per call, output bounded with `head`.
- Hard boundaries kept: **no restic/rclone/PBS repository initialized, no
  data transferred, nothing purchased, no secret value printed** (names,
  paths and sizes only in probes; role labels in this document).
- Question: OPS-05 is BLOCKED because no destination independent of the
  `<pve-node>` failure domain has been named
  ([backup-recovery-preparation.md](backup-recovery-preparation.md) section 1).
  This ticket only investigates whether a documented candidate already exists.

## Documented vs absent (repo-wide search on HEAD)

Search terms: `vps`, `hetzner`, `scaleway`, `ovh`, `backblaze`, `wasabi`,
`s3`, `storage box`, `sftp`, `rclone`, `garage`, `borg`, `kopia`.

| Term | Documented finding |
|---|---|
| `vps` | No subscription/host. Only: dormant `vps-suite` compose files with no container on `<docker-host>` ([docker-inventory.md](docker-inventory.md)), a generic hypothetical in a Tailscale audit, and upstream ZFS-on-VPS installer research |
| `hetzner` | 1 hit: provider auto-detection list of an upstream ZFS installer script ([upstream-research.md](upstream-research.md)). Not a subscription |
| `scaleway`, `ovh`, `backblaze`, `wasabi`, `storage box` | **0 hits** in `docs/` on HEAD |
| `sftp` | Transport design only: restic `sftp:` is the recommended default **once OPS-05 names the destination**. No SFTP destination host is documented |
| `s3` / `garage` | See matrix: an `<s3-host>` with Garage + RustFS is documented as Traefik routes; a Garage store created solely for this backup was explicitly **rejected** in [backup-recovery-preparation.md](backup-recovery-preparation.md) section 4 |
| `rclone` | Binary on `<truenas-vm>` with **0 remotes** (Gate 3); binary on the PVE node with no remote ([backup-inventory.md](backup-inventory.md)); absent on `<docker-host>`, its cron copies are broken. No remote **name** exists anywhere in evidence |
| `borg`, `kopia` | Not installed anywhere checked (Gate 3, [backup-inventory.md](backup-inventory.md)) |
| `restic` | Binary present (PVE node, `<truenas-vm>`); no repository, timer or remote configured. Mechanics proven only by the synthetic pilot |

`~/.ssh/config` host aliases (names only): one alias, a Windows tunnel
endpoint. It is not a documented VPS or backup host. No other remote-host
alias exists.

Issues corroborate the absence: #26 asks for an off-host copy decision
(still open), #46 records that no independent repository exists on the PVE
node, PBS container or NAS, and #83 states the ThinkCentre candidate is
absent and "does not unblock OPS-05 by itself".

## Host read-only findings (this pass, 2026-12-10)

| Probe | Result |
|---|---|
| `lsblk -d -o NAME,SIZE,TYPE,RM,MODEL` | 4 internal HDDs (12.7T class) + 1 internal NVMe (953.9G class). **Every device `RM=0`: no removable media attached** |
| `mount \| grep -E 'sd\|usb\|media'` | No USB/SD mount. The only match is the NFS media export of the NAS VM storage |
| `ls /mnt /media` | `/media` empty; `/mnt` holds only NFS mount points served by the NAS VM (same failure domain) |
| `df -hP` (head, non-system rows) | Root LV 94G/18G used; PBS NFS filesystem **2.0T total, 321G used, 1.7T available (16%)** — same figure as [pbs-restore-drill.md](pbs-restore-drill.md); all other non-root rows are NAS VM NFS exports |
| `/root` backup-named entries (names/sizes only) | Two backup-named scripts (754 B, 1.4K), one dated backup directory (12K total), plus `.bak` siblings of guest config files. Contents NOT read; efficacy `NOT VERIFIED` (unchanged from Gate 3) |
| `/opt` | Two unrelated tool directories; no backup tooling |
| `<truenas-vm>` rclone | Cited from Gate 3, not re-probed: binary present, **0 remotes**, no restic config dir, no repository on documented paths |

## Capacity tiers

Each figure is labelled with its source and date. Retention assumption for
the restic tiers: PBS-aligned `keep-daily 7 / keep-weekly 4 / keep-monthly 6`
with `--prune` ([backup-recovery-preparation.md](backup-recovery-preparation.md)
section 4), chunk-level dedup and compression, encrypted at rest.

| Tier | Content | Size estimate | Source / date |
|---|---|---|---|
| 1. Recovery configurations | PVE cluster config (consistent SQLite dump), host network/sshd/sysctl/cron/systemd operator units, package inventory, PBS `/etc/proxmox-backup` configs+keys, encrypted TrueNAS config export with secret seed | One snapshot is config/text scale: well under 1 GB plaintext (estimate; bundle sizes `NOT VERIFIED`, gates P1-P3 NOT RUN). With daily x7 + weekly x4 + monthly x6 and dedup over slowly-changing config, order-of-magnitude repo size **1-10 GB**; naive no-dedup upper bound 17 snapshots x <1 GB | Scope: [backup-recovery-preparation.md](backup-recovery-preparation.md) sections 1-3 (2026-12-10). No bundle was staged or measured |
| 2. Application data | `<docker-host>` active Docker volumes + SQLite DBs + app data dirs | Volumes: 75 total, 21.77 GB reported, 16.37 GB reclaimable (Docker upper-bound estimate) → active set **~5.4 GB derived** (21.77 - 16.37). SQLite: 181 MiB + 40 KiB observed. App data dirs under `/opt/stacks` not measured. Planning range with retention/dedup: **5-25 GB** | Gate 3 live 2026-12-10 (`docker system df`, SQLite names+sizes). Reclaimable is Docker's estimate, not proof of disuse |
| 3. Full guest backups | PBS datastore as the initial-transfer lower bound | **321G used** of 2.0T (NFS filesystem accounting), ~253-317 GiB deduplicated chunk content by date/accounting. Growth capped by the 2 TiB dataset quota and existing prune policy; initial seed = ~321G, then incremental only | Live `df` this pass (2026-12-10); [pbs-restore-drill.md](pbs-restore-drill.md) 321G/317 GiB; [backup-inventory.md](backup-inventory.md) 253 GiB (2026-12-10) |
| 4. Large NAS datasets | TrueNAS data pool | **3.89 TiB allocated** of 50.9 TiB (7%). Explicitly **out of scope** for any small destination; listed only to bound the problem | Gate 3 live 2026-12-10 (`zpool status` via guest agent) |

Transfer feasibility over the home WAN: **no measured bandwidth exists in
evidence**; the following are labelled ASSUMPTIONS for scale only, at
perfect efficiency (real restic/SFTP overhead makes them optimistic):

| Tier size | @20 Mbit/s upload (ASSUMPTION) | @100 Mbit/s (ASSUMPTION) | @400 Mbit/s (ASSUMPTION) |
|---|---|---|---|
| Tier 1: 1-10 GB | 7 min - 1.1 h | 1.3 min - 13 min | <1 min - 3.3 min |
| Tier 2: 5-25 GB | 33 min - 2.8 h | 7 min - 33 min | 1.7 min - 8.3 min |
| Tier 3 seed: 321 GB | ~36 h | ~7.1 h | ~1.8 h |
| Tier 4: 3.89 TiB | out of scope | out of scope | out of scope |

Reading: tiers 1-2 fit an overnight window under every assumption;
tier 3's initial seed is a one-off multi-hour transfer (incremental
updates afterwards are far smaller), and tier 4 is not a candidate.

## Alternatives matrix

Independence is judged against the `<pve-node>` failure domain: node loss
destroys sources, PBS container, datastore path and NAS VM together
([backup-inventory.md](backup-inventory.md) recovery graph). Cost constraint
for this ticket: **EUR 0 only** — no paid service may be proposed as an
action; paid options are recorded only as absent/blocked.

| Candidate | Evidence found | Independent of `<pve-node>`? | Capacity fit (tiers) | EUR 0? | Blockers |
|---|---|---|---|---|---|
| Existing VPS | **None documented** (see search table). No provider, host, or subscription in repo or SSH aliases | n/a | n/a | n/a | Nothing to use; acquiring one is a purchase, out of scope here |
| Existing SFTP storage | **None documented.** SFTP is only the designed transport, gated on OPS-05 naming a destination | n/a | Would fit tiers 1-3 if it existed | Unknown | No host documented |
| Existing cloud subscription storage (Hetzner / Scaleway / OVH / Backblaze / Wasabi / Storage Box) | **None documented.** Scaleway/OVH/Backblaze/Wasabi/Storage Box: 0 hits. Hetzner: installer-script mention only | n/a | n/a | No evidence of any existing (already-paid) subscription, so EUR 0 cannot be claimed | Any adoption = new purchase + separate approval |
| Independent removable storage | **Not attached today**: all `RM=0`, no USB/SD mount, `/media` empty (this pass). Operator-held rotated disks: **not documented anywhere** — `NOT VERIFIED` whether any exist | Yes, if operator-held off-node (rotation design is a decision, not evidence) | Tier 1 easily; tier 2 yes; tier 3 needs large media | Yes only if media already owned | No media identified; rotation/transport procedure needs its own approval |
| Other available hardware (ThinkCentre, OPS-05 original) | #83: hardware **absent**; roadmap only; "does not unblock OPS-05 by itself". Still unavailable; not re-searched per ticket | Yes, when it returns | Unknown until inventory (component level, #83) | Yes (already owned) | BLOCKED until hardware returns and passes #83 verification |
| Garage on `<s3-host>` (existing, note only) | Documented as routes only: `<s3-host>` serves Garage + RustFS (4 Traefik backends) per [service-dependency-graph.md](service-dependency-graph.md); object data coverage `NOT VERIFIED`; the host itself was never entered | **NOT VERIFIED**: physical placement of `<s3-host>` is undocumented; routes pass through Traefik on `<docker-host>` (same node), which proves nothing about the storage host's failure domain | **NOT VERIFIED**: no capacity/free-space evidence; Gate 3 did not enter it | Possibly (already running), but unverified | Independence and free capacity both unknown; also [backup-recovery-preparation.md](backup-recovery-preparation.md) rejected a Garage-for-backup store "while there is no S3 need" — that rejection targeted a *new* store, but the existing one still needs verification first |
| Other Traefik-routed LAN hosts (media/immich/etc.) | Documented as route targets only ([service-dependency-graph.md](service-dependency-graph.md) section 3.2), liveness mostly `NOT VERIFIED` | **NOT VERIFIED** for every one; same-LAN routing says nothing about physical independence | NOT VERIFIED (no capacity evidence) | Unknown | Same verification gap as Garage; mentioned for completeness, not candidates today |
| None / no documented candidate | **This is the evidence-based row**: no verified independent destination exists today | — | — | — | OPS-05 remains BLOCKED |

## Recommendation

**No verified independent destination exists today; OPS-05 remains
BLOCKED.** The cheapest unblock is an **operator-provided target**, in
this order of effort:

1. Zero-cost verification step (separate read-only approval): establish
   whether the existing `<s3-host>` Garage is physically outside the
   `<pve-node>` failure domain and has free capacity for tier 1. If both
   hold, it is the only EUR-0 candidate already running.
2. Failing that: an operator-supplied removable disk (rotated off-node)
   or the ThinkCentre when it returns (#83), or an explicitly approved
   paid target in a future ticket.

Smallest sufficient production step **once a target is verified** (gate
R1 in [backup-recovery-preparation.md](backup-recovery-preparation.md)):
a **tier-1 config-only encrypted restic repository** (PVE + PBS + TrueNAS
configs, daily x7 / weekly x4 / monthly x6, SFTP or local path on the
destination's own machine). At 1-10 GB it fits any candidate above and
breaks both recovery cycles (PBS container and NAS VM) identified in
[backup-inventory.md](backup-inventory.md). Tier 2 follows as R1b;
tier 3's 321G seed is a separate decision.

**Explicitly: production repository initialization (`restic init`) and
any data transfer need separate explicit approval.** Nothing in this
ticket authorizes either, and none was performed.

## NOT VERIFIED

- Physical placement / failure-domain independence of `<s3-host>` and of
  every other Traefik-routed LAN host; their free capacity.
- Whether operator-held rotated disks (or any off-node media) exist.
- Tier 1 bundle sizes (no staging run; gates P1-P3 NOT RUN) and the
  derived tier-1 repo size; TrueNAS export size and version.
- `<docker-host>` app data dirs under `/opt/stacks` sizes; active-volume
  breakdown beyond Docker's reclaimable estimate; in-container dump jobs.
- Home WAN upload bandwidth (all transfer times are labelled assumptions).
- Contents/efficacy of the backup-named scripts and dated directory under
  `/root` on `<pve-node>` (names/sizes only, by design).
- Any VPS, SFTP host, cloud subscription, or rclone remote existence —
  absence is by documented search over repo HEAD, SSH alias names, and
  Gate 3 presence checks, not by probing hosts that were never entered.

## Blockers

- **OPS-05 BLOCKED**: no approved independent destination; gate R1 cannot
  start. Cheapest unblock = operator-provided target (see Recommendation).
- ThinkCentre unavailable (#83 OPEN, OPS-26 roadmap): not a usable
  candidate today and not re-searched in this ticket.
- EUR 0 constraint: every cloud/VPS option would be a new purchase and
  needs a separate ticket and approval; none is proposed here.
- Garage/S3-host verification (placement + free space) needs its own
  read-only approval before it can be promoted from "note" to candidate.
- Key escrow must exist before any tier-1 repository: repo password in
  the operator password manager plus one sealed offline copy, never
  beside the destination ([backup-recovery-preparation.md](backup-recovery-preparation.md)
  section 1). NOT VERIFIED as in place.
