# Proxmox SSH Access Matrix

This document is the source-of-truth entry point for direct SSH access to the Proxmox host `pve.example` and its test guests. It is optimized for BrowserOS neo, the local data-search stack, and Pi agents that need repeatable commands without guessing host addresses, key handling, or Proxmox-managed file permissions.

Private keys, passwords, tokens, and ISO images stay outside Git. This repository stores procedures, public fingerprints, and safe scripts only.

## Authorized consumers

| Consumer | Allowed use | Boundary |
|---|---|---|
| BrowserOS neo | Authenticated Proxmox UI work and terminal workflows that use the workstation SSH key or agent | Never store the private key in the browser profile |
| Data-search stack | Evidence collection and read-only inspection through SSH | Do not bake the key into containers |
| Pi agents | Authorized Proxmox inspection and operations | Read-only by default; mutations require an explicit task |

## Current guests

| VMID | Hostname | OS | Observed address | Size | State |
|---:|---|---|---|---|---|
| <test-vmid-1> | `debian-test.example` | Debian 13 | DHCP; verify before use | 2 vCPU, 2 GiB, 16 GiB | running |
| <test-vmid-2> | `arch-test.example` | Arch Linux | DHCP; verify before use | 2 vCPU, 2 GiB, 16 GiB | running |
| <test-vmid-3> | `fedora-test.example` | Fedora 44 | DHCP; verify before use | 2 vCPU, 2 GiB, 16 GiB | running |
| <windows-test-vmid> | `windows-test.example` | Windows 11 Pro | DHCP, check before use | 4 vCPU, 8 GiB, 64 GiB | running |

Addresses are DHCP observations, not reservations. Recheck with `pct exec <VMID> -- ip -4 -o addr show dev eth0` for LXC or `qm guest exec <VMID> -- ipconfig` for Windows.

## Quick path

1. Read [SSH access](access.md) before adding SSH access.
2. Read [test-matrix.md](test-matrix.md) before running a test.
3. Read [windows.md](windows.md) before touching the Windows VM.
4. Read [Ansible automation evidence](ansible-automation.md) before using the scaffold.
5. Read [compatibility-matrix.md](compatibility-matrix.md) before claiming an LXC or VM route works.
6. Read [sata-link-recovery-plan.md](sata-link-recovery-plan.md) before any physical disk work on the storage host.
7. Read [ata3-monitoring-evidence.md](ata3-monitoring-evidence.md) before trusting guest-side SMART alerts on the storage host.
8. Keep guests on `vmbr0`, isolated from production.
9. Never commit private keys or credentials.

## Ticket-derived guidance

The Proxmox tickets mapped from P-Erdr (source issues #59, #63, #64, #137) are delivered here as local issues #2-#5. The operational detail stays in this directory:

| Document | Scope | Source ticket |
|---|---|---|
| [lxc-capability.md](lxc-capability.md) | Safe LXC capability evidence and the Docker-only fallback | [#59](https://github.com/darkrei08/pi-herdr-orchestration/issues/59) |
| [pbs-verification.md](pbs-verification.md) | PBS version gate and backup verification | [#63](https://github.com/darkrei08/pi-herdr-orchestration/issues/63) |
| [pbs-restore-drill.md](pbs-restore-drill.md) | PBS verify-job design and isolated restore-drill procedure (design only, NOT RUN) | none: host-verified design |
| [compatibility-matrix.md](compatibility-matrix.md) | LXC/VM compatibility matrix and safety boundary | [#64](https://github.com/darkrei08/pi-herdr-orchestration/issues/64) |
| [retention-plan.md](retention-plan.md) | Redacted RAM, retention, Docker and thin-pool planning | [#137](https://github.com/darkrei08/pi-herdr-orchestration/issues/137) |
| [backup-inventory.md](backup-inventory.md) | Backup inventory, recovery dependency graph, untested restores and single-failure-domain risks | [#46](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/46) |
| [guest-inventory.md](guest-inventory.md) | Read-only guest inventory by role (OPS-04/06, OPS-24): filesystem/memory/swap and Docker aggregates, in-guest backup-mechanism presence, DNS primary/secondary probe results; protected guests excluded | [#81](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/81) |
| [backup-recovery-preparation.md](backup-recovery-preparation.md) | Offline backup preparation (design + synthetic restic pilot only): PVE/PBS config capture, TrueNAS export procedure, restic/Backrest decision and approval gates | none: host-verified design |
| [thinkcentre-roadmap-83.md](thinkcentre-roadmap-83.md) | OPS-26 ticket #83 deliverable (2026-12-11): NOT VERIFIED component-level inventory template + return-day commands (no serials), ranked roles ((a) OPS-05 backup target winner, (b) secondary DNS after #81 Option A, (c) monitoring/PBS satellite) with dissenting conditions, per-role prerequisites, OPS-05 BLOCKED-to-VERIFIED gate; OPS-05 stays BLOCKED, nothing authorized | [#83](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/83) |
| [thinkcentre-return-roadmap.md](thinkcentre-return-roadmap.md) | ThinkCentre return roadmap (OPS-26, 2026-12-11): hardware absent, return-day read-only inventory commands, ranked roles ((a) OPS-05 backup target winner, (b) secondary DNS, (c) monitoring/PBS satellite), per-role prerequisites, OPS-05 BLOCKED-to-VERIFIED gate; inventory NOT RUN, nothing authorized | [#83](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/83) |
| [sata-link-recovery-plan.md](sata-link-recovery-plan.md) | `ata3` 1.5 Gbps downshift: bay mapping, pool export gate, guest config invariants, bay/cable/drive isolation and acceptance criteria | none: not ticket-derived |
| [ata3-monitoring-evidence.md](ata3-monitoring-evidence.md) | `ata3` evidence: confirmed host observations, guest-side SMART gap, pool state and the host monitor | none: not ticket-derived |
| [sata-aoostar-response-analysis.md](sata-aoostar-response-analysis.md) | AOOSTAR community response on the `ata3` downgrade analysed against host evidence (bay number still NOT VERIFIED), ranked solutions and the support request sent 2026-12-11 | [#25](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/25) |
| [disk-health-deployment-evidence.md](disk-health-deployment-evidence.md) | Gate A deployment of the reviewed disk-health collector (OPS-13/15, issues #31/#33): backup, checksum-verified install, one manual cycle with a CRC-growth alert, rollback available | [#31](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/31) |
| [exporter-decision.md](exporter-decision.md) | N3 minimum-telemetry decision (issue #31): B11 scheduled-run verdict, exporter presence classes, Option A collector metrics textfile (`DISK_HEALTH_METRICS_FILE`) implemented offline, #36 metric mapping, footprint/security and gated install plan with rollback; no host install | [#31](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/31) |
| [notification-delivery.md](notification-delivery.md) | N5 notification delivery verification (issues #31/#26): read-only PVE/PBS matcher+target classes, local postfix/smartd mail path classes (incl. existing `-m`/`-M exec` wiring), per-hop delivery map (mailbox arrival NOT VERIFIED), gated test procedures, smartd wiring proposal, consolidated N1-N4 collector deploy pack with checksum pin and one-sentence approval template; B11 NOT YET DUE at observation; nothing sent, nothing changed | [#31](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/31) |
| [ansible-automation.md](ansible-automation.md) | Minimal Ansible baseline for already-approved host configuration (Ticket K, issue #35): checksum-pinned disk-health collector install + single cron entry, smartmontools assert-only, PBS `weekly-verify` read-back only; `ansible/` tree, check-mode procedure, rollback per task; offline authoring + local validation only, no real-host run | [#35](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/35) |
| [large-guest-backups.md](large-guest-backups.md) | Backing up large or busy guests: measured failure modes, verified `vzdump` options and the practices to apply | none: not ticket-derived |
| [ata3-3gbps-test-evidence.md](ata3-3gbps-test-evidence.md) | `ata3` 3.0 Gbps test: the sysfs speed limit is read-only, 20 GB read at 1.5 Gbps added no errors | none: not ticket-derived |
| [setup-ai-4.0.11-validation-plan.md](setup-ai-4.0.11-validation-plan.md) | setup-ai 4.0.11 validation plan across disposable Debian 13, Arch and Fedora 44 LXCs and the Windows VM | none: not ticket-derived |

A row without recorded evidence stays `NOT RUN` or `BLOCKED`. Rows marked `none: not ticket-derived` come from host measurements and installer validation runs, so they have no imported source issue. None of these documents authorizes a live Proxmox action; the mapped tickets did not include one.

## Host optimization

Charted from a read-only audit of the WTR Pro node under map
[#19 Proxmox host optimization and resource management](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/19).

| Document | Scope |
|---|---|
| [host-optimization-audit.md](host-optimization-audit.md) | Sanitized live inventory, pressure baselines, reconciliation with older docs |
| [memory-and-swap-policy.md](memory-and-swap-policy.md) | Memory budget, swap/zswap/zram options, overcommit and KSM proposals |
| [memory-swap-measurement-2026-12-11.md](memory-swap-measurement-2026-12-11.md) | Dated busy-window swap/PSI trigger evidence (issue #23) |
| [cpu-ksm-assessment.md](cpu-ksm-assessment.md) | CPU/KSM/thermal read-only assessment (issue #33, Ticket H): amd-pstate-epp driver, performance governor and EPP on all policies, KSM off with retained sharing stock, hwmon temperatures; governor trial and KSM keep-state verdicts as text only, WAITING APPROVAL |
| [ssh-network-assessment.md](ssh-network-assessment.md) | SSH/security/network read-only assessment (issues #32/#34, Ticket J): sshd effective classes, key-only-in-practice auth, fail2ban active with PVE firewall disabled, single 2.5 Gb/s NIC with uniform 1500 MTU, NFS 4.2 storage classes; gated hardening/keepalive candidates as text only, WAITING APPROVAL |
| [guest-rightsizing.md](guest-rightsizing.md) | Guest memory right-sizing proposal (issue #22, Wave E): fresh per-role configured/resident/peak/swap snapshot merged with Gate 3 in-guest measurements, nested-workload accounting, conservative/extended return scenarios and gated per-row procedures; proposal only, no resize applied |
| [truenas-arc-analysis.md](truenas-arc-analysis.md) | TrueNAS ARC/L2ARC read-only baseline (issue #24): hit ratios, L2ARC byte return, dataset classes, ranked ARC caps with guest-vs-host RAM accounting; no change applied |
| [retention-classification.md](retention-classification.md) | Docker/tmpfs/cache/log retention classification (issue #28, H08): host journald and log2ram bounds, Docker `system df` reclaimable classes by role, per-guest tmpfs/journal classes, ESSENTIAL/RECLAIMABLE/UNBOUNDED verdicts and bounded-retention proposals P1-P8 with rollback; read-only, no prune or delete executed, all changes WAITING APPROVAL |
| [agent-admission-control.md](agent-admission-control.md) | Pi/Herdr admission policy built on PSI and swap churn |
| [thin-pool-reconciliation.md](thin-pool-reconciliation.md) | Thin-pool reconciliation (OPS-21, design + measurement only): fresh pool/VG aggregates, reconciliation of the 75% readings against the unreproduced 81.95%, threshold headroom and separate approval gates. No storage change authorized |
| [benchmark-plan.md](benchmark-plan.md) | Scenarios, metrics and procedure that judge every host change |
| [optimization-benchmark.md](optimization-benchmark.md) | Coherent before/after design (issue #36, Ticket L): dated A-K baseline table, profiles P0-P4 with safety caps, per-profile metric set, change-at-a-time matrix for Waves D/E/F/G/H/I gated items, execution protocol and status-today split; design only, every arm NOT RUN |
| [optimization-reconciliation.md](optimization-reconciliation.md) | Waves A-L reconciled against maps #19/#38/#6/#63: authoritative execution table, per-ticket acceptance vs verified state, superseded assumptions, reordered P0-P3 backlog and proposed map comments; read-only, no GitHub write |
| [community-scripts-audit.md](community-scripts-audit.md) | Community Scripts audit (#29): installed helpers traced to upstream, per-script verdicts, ProxMenux items handed to OPS-17 |
| [proxmenux-audit.md](proxmenux-audit.md) | ProxMenux audit: installed menu, monitor, bridge tuning, sysctls and log2ram overlay attributed to upstream pins, per-item verdicts, rollback commands not executed |

Nothing in this section has been applied to the host. Every proposal carries its
baseline and rollback value and needs its own approved unit.

## Docker application stack

The Docker host and the applications it runs are inventoried in
[docker-inventory.md](docker-inventory.md): running and dormant Compose projects, network
exposures, privileges, resource footprint, reclaimable space and unresolved names.

The runtime dependency graph between those services, DNS and backup is in
[service-dependency-graph.md](service-dependency-graph.md).

## Docker management

| Document | Scope | Source ticket |
|---|---|---|
| [docker-management-platform-decision.md](docker-management-platform-decision.md) | Controller comparison, the keep-Dockhand decision, the BSL boundary and the Komodo exit path | local #45 (HL-20) |

## Software adoption

| Document | Scope |
|---|---|
| [software-adoption-policy.md](software-adoption-policy.md) | License classes, pre-adoption checklist, register format, and the MinIO case study |

## DNS

| Document | Scope | Source ticket |
|---|---|---|
| [dns-architecture.md](dns-architecture.md) | Current resolver state, Technitium target with native clustering, `dnsweaver` record ownership, deletion safety, token permissions and rollback | local #47 (HL-40) |
| [dns-secondary-resolver-evidence.md](dns-secondary-resolver-evidence.md) | OPS-24 (#81) re-probe: resolver ownership by UDP/TCP `dig`, dead-secondary root cause, gated smallest-fix options A/B/C and the isolated Technitium pilot plan; no DNS configuration changed | [#81](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/81) |
| [dns-ownership-survey-81.md](dns-ownership-survey-81.md) | OPS-24 (#81) read-only survey from a second host: measured-live vs documented vs NOT VERIFIED ownership table, dead-secondary root cause, approval-gated smallest fix (G-81-A) and isolated Technitium pilot plan (G-81-B); probe script `scripts/proxmox/dns-resolver-probe.py` | [#81](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/81) |

## Network and VLAN migration

Research imported from the OPNsense/VLAN migration map
[#6](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/6).
Research notes only: no router, switch or DNS configuration was changed.

| Document | Scope | Source ticket |
|---|---|---|
| [opnsense-vm-requirements.md](opnsense-vm-requirements.md) | OPNsense on Proxmox: official sizing requirements, community-script status, retrieval date 2026-12-08 | [#10](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/10) |
| [switch-ap-shortlist.md](switch-ap-shortlist.md) | 802.1Q switch and AP shortlist for the VLAN migration, balanced pick and budget floor | [#13](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/13) |
| [zyxel-dx3301-t1-easy-bridge.md](zyxel-dx3301-t1-easy-bridge.md) | What the DX3301-T1 "Easy Bridge" setting actually changes, verified vs undocumented | [#14](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/14) |
| [dhcp-dns-ownership.md](dhcp-dns-ownership.md) | DHCP/DNS ownership options after moving the router to OPNsense, with SPOF/loop/lease/VLAN comparison | [#15](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/15) |
| [ipv6-handling.md](ipv6-handling.md) | IPv6 prefix delegation on the bridged FTTH WAN, per-VLAN DHCPv6/RA and Pi-hole RDNSS handling, read-only tests and recommendation; recovered from unmerged draft `3a5bf58` (2026-12-09), nothing run against a live host | [#6](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/6) |

## Research and repository identity

| Document | Scope |
|---|---|
| [upstream-research.md](upstream-research.md) | Comparative index of upstream projects: what they do, licenses, maintenance, patterns worth adopting |
| [repository-rename-gate.md](repository-rename-gate.md) | Inventory for renaming this repository to `homelab`: everything bound to the old name. Inventory only, the rename was not executed |

## File Manager

| Document | Scope |
|---|---|
| [file-manager-installation.md](file-manager-installation.md) | Repeatable install and operations guide for FileBrowser Quantum in the unprivileged file-manager LXC: host NFS mounts, pivot idmap, pinned native install, Ansible converge, credential rotation, guard, backup/snapshot/restore, troubleshooting; trial-only Compose snippets for the challengers |
| [file-manager-lxc.md](file-manager-lxc.md) | Deployed runbook and live-verified evidence: guest config, bind-mount matrix, identity mapping, mount lifecycle, security boundaries, CLOSE acceptance pass |
| [file-manager-comparison.md](file-manager-comparison.md) | Quantum vs NextExplorer vs FileX: per-criterion scoring, measured trials, TrueNAS linking notes, cleanup record |

## Boundaries

- Proxmox node: `pve.example`.
- Protected containers: CT `<protected-vmid-a>` and `<protected-vmid-b>`; do not touch them.
- Test guests use VMIDs from the reserved test range `<test-vmid-range>`.
- VM <windows-vmid> was deleted with `--purge` after verification; no backup or snapshot was created.
- Windows build and tuning details live in [Windows operations](../windows/README.md).

## Consolidated repository

This access matrix is the canonical Proxmox access document in the consolidated playbook. The imported source history remains available in this repository; no standalone local copy is retained.
