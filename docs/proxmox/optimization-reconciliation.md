# Optimization reconciliation: waves A-L against maps #19, #38, #6, #63

Status: **READ-ONLY RECONCILIATION**. This document compares the verified
outcome of waves A-L (2026-12-10 session) with the current state of the four
Wayfinder maps. It was produced with no host access and with GitHub reads
only (`gh issue view` / `gh issue list` / sub-issue reads). Nothing here
authorizes a host, guest, DNS, firewall, backup-schedule, or GitHub change.
Closure recommendations are proposals for the master; this ticket posted no
GitHub comment and closed nothing.

| Item | Value |
|---|---|
| Repository | `darkrei08/proxmox-remote-operations-playbook` |
| Base | `origin/dev` at `4f9bbd9` (merge of PR #134, Wave L); `origin/main` at `0889a37` recorded from `git ls-remote`, not used as base |
| Maps read | [#19](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/19), [#38](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/38), [#6](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/6), [#63](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/63) |
| Wave evidence | [pbs-restore-drill.md](pbs-restore-drill.md) sections 6, 8, 9, 10; [disk-health-deployment-evidence.md](disk-health-deployment-evidence.md); [truenas-arc-analysis.md](truenas-arc-analysis.md); [guest-rightsizing.md](guest-rightsizing.md); [memory-and-swap-policy.md](memory-and-swap-policy.md); [agent-admission-control.md](agent-admission-control.md); [retention-classification.md](retention-classification.md); [cpu-ksm-assessment.md](cpu-ksm-assessment.md); [thin-pool-reconciliation.md](thin-pool-reconciliation.md); [ssh-network-assessment.md](ssh-network-assessment.md); [ansible-automation.md](ansible-automation.md) Ticket K; [optimization-benchmark.md](optimization-benchmark.md) |

State vocabulary (from the ticket brief): `READY`, `RUNNING`, `REVIEW`,
`VERIFIED OFFLINE`, `VERIFIED RUNTIME`, `WAITING APPROVAL`, `BLOCKED`,
`RELEASED`. `RELEASED` is used only where a merged PR/commit is the evidence
and no live runtime claim is made. A merged PR is recorded under **PR**; it
is not, by itself, a claim that a reviewer approved a live change. Where a
GitHub issue is open, the issue state below is the state actually read in
this pass, never inferred from a document.

**Tracker refresh against `origin/dev` at `c340ef3`** (map realignment for
#63/#19/#38; verified via `gh` and in-tree at `c340ef3`, superseding the
stale cells below where they conflict): #81 DNS survey merged `3205a80`
([dns-ownership-survey-81.md](dns-ownership-survey-81.md), gates G-81-A/B not
applied) and #81 is CLOSED; #83 ThinkCentre roadmap merged `a4f4940`
([thinkcentre-roadmap-83.md](thinkcentre-roadmap-83.md), inventory NOT
VERIFIED, OPS-05 stays BLOCKED) and #83 stays OPEN; #93 embedder live
evidence is on `dev` via PR #189 merge `1f21b6d` (repo-root path
`benchmarks/isolation-live-evidence-93.md`; test5 PASS-refused live,
test6 importer FAIL-observed inherited, test8 generic FAIL-observed by
design, `all_nine_refused=false`, ticket OPEN);
#34 layout A-E landed `3118161`, SATA cause and per-mount NFS options NOT
VERIFIED, physical units pending; #35 offline authoring merged PR #133,
real-host `--check` NOT RUN; #36 busy-window peaks recorded, quiet-host P0
NOT RUN; #89/#92/#94/#95/#96-#103 are CLOSED and are not the open frontier.
The appendix proposed comments below predate this refresh and are kept as
the historical proposal text.

## 1. Execution table (authoritative)

Priority follows the goal order in the brief, adjusted only for a stated
dependency (section 6). "Dependency" names the ticket or gate that must move
first. Runtime evidence links the wave document that carries the dated
sample or execution record; `NOT RUN` is stated where no execution happened.

| Ticket | Issue | Parent Map | Priority | Dependency | State | Review | Tests | PR | Runtime evidence |
|---|---|---|---|---|---|---|---|---|---|
| A1 PBS backup errors: stale-lock root cause | [#26](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/26) (OPEN, H06) | [#19](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/19) | P0 | none for diagnosis; lock removal is a separate gate | WAITING APPROVAL | merged docs PR #108 | read-only task/log reconstruction; no lock removed, no backup run | [#108](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/108) MERGED | [pbs-restore-drill.md](pbs-restore-drill.md) section 8: one guest locked since 2026-12-08, 27 of 28 guests OK in the 2026-12-09 and 2026-12-10 runs |
| A2 PBS verify job configured | [#26](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/26), [#46](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/46) (both OPEN) | [#19](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/19), [#38](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/38) | P0 | memory gate re-sample before any run; PBS 4.2.14 has no single-snapshot scope | VERIFIED RUNTIME (configured only; execution NOT RUN) | merged docs PR #106, #111 | Gate 2A re-verification read-back: all section 6 fields MATCH, drift NONE; 0 snapshots verified | [#106](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/106), [#111](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/111) MERGED | [pbs-restore-drill.md](pbs-restore-drill.md) sections 6 and 9: exactly one `weekly-verify` job, first scheduled run 2026-12-13 05:00 if unchanged |
| A3 / 2B restore-drill qualification and one execution | [#26](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/26) (OPEN, H06) | [#19](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/19) | P0 | one-time operator approval (consumed, does not carry over) | VERIFIED RUNTIME (single PASS execution) | merged docs PR #112, #114, #115 | hard gates sampled twice PASS; timed restore 13.71 s; sentinel MATCH; drill guest destroyed and verified absent | [#112](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/112), [#114](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/114), [#115](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/115) MERGED | [pbs-restore-drill.md](pbs-restore-drill.md) section 10: proves one small-guest restore inside the single-host failure domain only |
| B1 collector device-scan fix | [#55](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/55) (CLOSED) | [#19](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/19) via [#31](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/31) | P1 | none | RELEASED | merged PR #118 | `bash tests/disk-health/run.sh` recorded in [#55](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/55) acceptance and wave evidence | [#118](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/118) MERGED | [disk-health-deployment-evidence.md](disk-health-deployment-evidence.md): deployed script finds the SAT-class devices on the host |
| B2 collector deployment (Gate A) | [#31](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/31) (OPEN, H11) | [#19](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/19) | P1 | explicit operator authorization (received for Gate A) | VERIFIED RUNTIME | merged docs PR #118 | offline gate 25 passed, 0 failed before host contact; checksum matched after install; one manual cycle exited 1 (designed CRC-growth alert) | [#118](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/118) MERGED | [disk-health-deployment-evidence.md](disk-health-deployment-evidence.md): `DEPLOYED / VERIFIED RUNTIME`, cron entry kept unchanged |
| C admission policy spec and activation | [#27](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/27) (OPEN, H07). Owning implementation is in the orchestration repository per the [#27](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/27) body; local [#16](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/16) in this repository is the closed #6 firewall-policy ticket and is **not** the admission owner - the two numbers must not be conflated | [#19](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/19) | P1 | [#27](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/27) depends on H01 and H03 decisions; activation is a separate owned-repo gate | VERIFIED OFFLINE in owning repo / WAITING APPROVAL for activation (implemented off-by-default, NOT ACTIVATED here) | owning-repo review PASS for [PR #17](https://github.com/darkrei08/pi-extensible-workflows/pull/17); owning CI `check` FAILURE recorded as a pre-existing audit failure, zero dependency diff in the PR | spec carries 27 decision vectors, all encoded in the owning repo; admission tests 10/10 pass there; live `dry_run` log validation `NOT RUN`; installed package in this session NOT replaced | spec merged in this repository ([agent-admission-control.md](agent-admission-control.md) OPS-20); [PR #17](https://github.com/darkrei08/pi-extensible-workflows/pull/17) MERGED 2026-12-10 in darkrei08/pi-extensible-workflows, implementing [#27](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/27) (implementation part of owning [#16](https://github.com/darkrei08/pi-extensible-workflows/issues/16)) | [agent-admission-control.md](agent-admission-control.md): policy specification; owning implementation is off by default, `dry_run` before any `enforce`; production activation is a separate gate, no admission log exists on this host and admission is NOT ACTIVATED here |
| D TrueNAS ARC/L2ARC analysis | [#24](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/24) (OPEN, H04) | [#19](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/19) | P2 | H01 budget; any tunable change is a separate gate | VERIFIED RUNTIME (read-only measurement; no change applied) | merged docs PR #124 | four samples 26-94 s apart; 10-minute spaced re-sample `NOT RUN`; no benchmark write issued | [#124](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/124) MERGED | [truenas-arc-analysis.md](truenas-arc-analysis.md): ARC overall hit 99.84%, size 17.69 GiB vs target 18.86 GiB, L2ARC byte return 7.9% |
| E guest right-sizing proposal | [#22](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/22) (OPEN, H02) | [#19](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/19) | P2 | H01; each resize needs its own gated unit with a fresh backup check | WAITING APPROVAL | merged docs PR #125 | fresh Wave E snapshot plus Gate 3 in-guest data; no resize, balloon change, start, stop, snapshot, or reboot executed | [#125](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/125) MERGED | [guest-rightsizing.md](guest-rightsizing.md): proposal only, every change `WAITING APPROVAL` |
| F swap / ZSWAP measured analysis | [#23](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/23) (OPEN, H03) | [#19](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/19) | P2 | H01; live swap change is a separate approved unit, swap never disabled without an approved plan | VERIFIED RUNTIME (read-only measurement; no change applied) | merged docs PR #126 | near-zero swap traffic measured (`pswpin`/`pswpout` deltas, `vmstat`); long-window trend `NOT VERIFIED` | [#126](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/126) MERGED | [memory-and-swap-policy.md](memory-and-swap-policy.md) Wave F section: occupancy about 99.99% used, traffic near zero - occupancy, not thrash, is the condition |
| G Docker/tmpfs/cache/log retention classification | [#28](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/28) (OPEN, H08) | [#19](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/19) | P2 | H01; prune/delete is a separate approved unit | VERIFIED RUNTIME (read-only classification; no prune executed) | merged docs PR #128 | host and per-guest journal/tmpfs classes sampled; no delete, prune, vacuum, or restart executed | [#128](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/128) MERGED | [retention-classification.md](retention-classification.md): proposals P1-P8 text only, `WAITING APPROVAL`; docker-host journald unbounded by config |
| H CPU/KSM/thermal read-only assessment | [#33](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/33) (OPEN, H13) | [#19](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/19) | P2 | H00; any sysfs/governor/KSM write is a separate approved unit | VERIFIED RUNTIME (read-only assessment; no change applied) | merged docs PR #129 | busy-host samples only; no idle-window sample taken; no `cpupower`, sysfs write, or service change made | [#129](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/129) MERGED | [cpu-ksm-assessment.md](cpu-ksm-assessment.md): all 16 policies `performance` governor/EPP; KSM `run=0` inside `ksmtuned` 0/1 oscillation with retained sharing stock |
| I thin-pool operational decisions | [#25](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/25) (OPEN, H05) | [#19](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/19) | P2 | H00; storage changes are separate approved units | VERIFIED RUNTIME (measurement; no storage change) | merged docs PR #131 | reproduced readings only; `fstrim` `NOT RUN` by ticket design; I/O tuning measurement `NOT RUN` | [#131](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/131) MERGED | [thin-pool-reconciliation.md](thin-pool-reconciliation.md): pool about 75% data in every reproduced reading, VG free 8.00 GiB; discard path split by guest class (see section 2) |
| J SSH/security/network read-only assessment | [#32](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/32) (OPEN, H12), [#34](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/34) (OPEN, H14, depends on H05) | [#19](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/19) | P2 | H12 independent; H14 depends on H05; live sshd/network change needs console access and a second session | VERIFIED RUNTIME (read-only assessment; no change applied) | merged docs PR #132 | busy-host sample; no password-auth attempt, port scan, or bandwidth test run | [#132](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/132) MERGED | [ssh-network-assessment.md](ssh-network-assessment.md): key-only in practice but `PermitRootLogin yes` with password auth enabled in config; fail2ban active, PVE firewall disabled; single 2.5 Gb/s NIC class, uniform 1500 MTU |
| K Ansible `pve-host-baseline` | [#35](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/35) (OPEN, H15) | [#19](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/19) | P2 | H02, H03, H04, H05 decisions must exist before automating them; real-host run is a separate approved unit | VERIFIED OFFLINE | merged PR #133 | `--syntax-check` PASS, `ansible-lint --offline` PASS, `yamllint` PASS (warnings only), localhost readback assert behaved as designed on the control host; real-host `--check --diff` `NOT RUN` | [#133](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/133) MERGED | [ansible-automation.md](ansible-automation.md) Ticket K: manages only already-approved collector/cron state plus PBS read-back; no host contacted by Ansible |
| L coherent before/after benchmark design | [#36](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/36) (OPEN, H16) | [#19](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/19) | P2 | H02-H08, H13-H15 decisions; every arm needs its change separately approved and applied first | VERIFIED OFFLINE (design only) | merged docs PR #134 | no heavy benchmark executed; boot time `NOT RUN`; every profile arm `NOT RUN` | [#134](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/134) MERGED | [optimization-benchmark.md](optimization-benchmark.md): dated A-K baseline table, profiles P0-P4, change-at-a-time matrix, execution protocol |
| HL-30 backup inventory (guest-internal gap) | [#46](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/46) (CLOSED; tracker refresh at `c340ef3` via `gh`; guest-internal gap wording below is the historical waves A-L read) | [#38](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/38) | P0 | application-native coverage tracked under [#26](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/26) | RELEASED (closed at tracker refresh; see note) | merged docs PR #113 area and [backup-inventory.md](backup-inventory.md) | host-level inventory `PASS`; per-application dumps inside guests `NOT VERIFIED`; Forge backups out of scope | see [backup-inventory.md](backup-inventory.md) | [backup-inventory.md](backup-inventory.md): restore tests `NOT RUN` at inventory time; the single Gate 2B drill (section 10 above) is the only executed restore in this session |
| HL-00b repository rename execution | [#50](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/50) (OPEN, `ready-for-human`) | [#38](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/38) | P3 | explicit operator approval while dependent sessions run; HL-00 inventory [#39](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/39) (CLOSED) is the prerequisite | WAITING APPROVAL | none | rename-gate inventory complete; rename not executed | none | [repository-rename-gate.md](repository-rename-gate.md): inventory only, executed nowhere; repository still resolves under the old name in this pass |
| DNS secondary repair | [#81](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/81) (CLOSED, OPS-24; tracker refresh at `c340ef3`: DNS survey merged `3205a80`, gates G-81-A/B not applied) | [#38](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/38) (via [#47](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/47) CLOSED) | P2 | smallest fix is a separate approval gate; Technitium migration only after a working secondary | WAITING APPROVAL | merged docs PR #110 | UDP+TCP probes recorded: primary answers, configured secondary unreachable (UDP timeout, TCP unreachable, neighbour FAILED); no DNS configuration changed | [#110](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/110) MERGED | [gate3-readonly-inventory.md](gate3-readonly-inventory.md) OPS-24 section and [dns-architecture.md](dns-architecture.md): gated repair proposal exists, not executed |
| Tailscale readiness | [#82](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/82) (CLOSED, OPS-25) | [#38](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/38) | P3 | install/join is a separate explicit approval; placement must not replace the primary resolver | RELEASED (readiness only) | merged docs PR #116 | read-only presence/state checks; nothing installed, joined, or reconfigured by the ticket | [#116](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/116) MERGED | [tailscale-readiness.md](tailscale-readiness.md): no Tailscale client on the PVE host (binary absent, service inactive); a guest-local enrolment pre-exists and was not entered beyond aggregate state |
| ThinkCentre return roadmap | [#83](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/83) (OPEN, OPS-26; tracker refresh at `c340ef3`: roadmap merged `a4f4940`, inventory NOT VERIFIED, OPS-05 stays BLOCKED) | [#38](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/38) | P3 | hardware must physically return; OPS-05 stays BLOCKED until its own verification passes | BLOCKED | merged docs PR #117 | documentation-only pass; no host contacted; component inventory `UNKNOWN` | [#117](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/117) MERGED | [thinkcentre-readiness.md](thinkcentre-readiness.md): hardware currently ABSENT, roadmap only |
| Docker Compose standardization (OPS-22 in brief) | no separate OPS-22 issue located by title search in this pass; governing decision is [#45](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/45) (CLOSED, HL-20) | [#38](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/38) | P3 | Compose-standard details are still listed under [#38](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/38) "Not yet specified" | READY (decision recorded; standard detail not yet specified) | merged decision doc | inventory and platform decision only; no Compose file edited | see [docker-management-platform-decision.md](docker-management-platform-decision.md) | [docker-inventory.md](docker-inventory.md): stacks inventoried read-only; [docker-management-platform-decision.md](docker-management-platform-decision.md): keep Dockhand, Compose+Git+Ansible remain source of truth |
| Backrest / Restic file-and-app backup | tracked under [#26](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/26) / [#46](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/46); design in [backup-recovery-preparation.md](backup-recovery-preparation.md) | [#38](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/38) | P1 | independent destination (OPS-05) and key escrow must exist first | BLOCKED | none for production deployment | synthetic restic pilot `PASS` offline only; every production step `NOT RUN`; Backrest stack validated by `docker compose config` only in the design record | none | [backup-recovery-preparation.md](backup-recovery-preparation.md) and [independent-backup-destination.md](independent-backup-destination.md): no repository initialized on any host, no independent destination verified |
| Technitium / dnsweaver target | [#47](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/47) (CLOSED, HL-40 architecture) then [#81](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/81) | [#38](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/38) | P2 | [#81](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/81) working secondary first; second physical host for the secondary node | WAITING APPROVAL | merged architecture PR #51 (per [#38](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/38) decisions) | architecture only; no Technitium instance installed, no `dnsweaver` run executed | see [dns-architecture.md](dns-architecture.md) | [dns-architecture.md](dns-architecture.md): Technitium native clustering is the target, `dnsweaver` the record-automation choice; neither deployed |
| Garage S3 for backup | no dedicated issue read; position recorded in [backup-recovery-preparation.md](backup-recovery-preparation.md) section 4 and [independent-backup-destination.md](independent-backup-destination.md) | [#38](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/38) | P3 | an actual S3 need must exist; existing Garage placement/capacity are `NOT VERIFIED` | BLOCKED (rejected for backup-only use) | none | no capacity or independence evidence; host never entered in Gate 3/Ticket E passes | none | [independent-backup-destination.md](independent-backup-destination.md) matrix: Garage store created solely for this backup explicitly rejected; existing-instance independence `NOT VERIFIED` |
| Clustering / Kubernetes | no implementation issue read; [#38](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/38) priority 07 | [#38](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/38) | P3 | host stability, backup independence, and a recorded go/no-go must come first | READY (decision not yet taken; nothing implemented) | none | none; explicitly out of scope to implement in [#38](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/38) | none | [dns-architecture.md](dns-architecture.md): "Do not add Kubernetes just to get DNS redundancy" |
| Paperless scaffold V0-1 | [#87](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/87) (CLOSED) | [#63](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/63) | P2 | none for scaffold; first boot/measurement belong to later tickets | RELEASED | delegated review recorded in PR #104 body (initial FAIL on digest pinning and egress-by-default, both fixed before merge) | `docker compose config` PASS (base and profile overrides); YAML parse PASS; stack not booted on this host in PR #104 | [#104](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/104) MERGED | `stacks/paperless/` pinned by tag and digest, loopback-only, restricted egress by default |
| Paperless benchmark foundation V0-8a | [#88](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/88) (CLOSED harness part) | [#63](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/63) | P2 | full-corpus measurement is [#95](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/95) | RELEASED | merged PR #104 and #120 | smoke corpus generator `--check` PASS (48 documents, 0 mismatches, deterministic rerun) at PR #104; scanned fixtures in PR #120 | [#104](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/104), [#120](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/120) MERGED | `benchmarks/` smoke subset and protocol; no engine measured in the foundation slice |
| Paperless V0-2 ingestion paths | [#89](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/89) (CLOSED; tracker refresh at `c340ef3` via `gh`; acceptance measured before closure — see State) | [#63](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/63) | P2 | depends on V0-1 scaffold ([#87](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/87) CLOSED) | RELEASED (closed at tracker refresh) | merged PRs [#121](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/121), [#140](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/140), [#163](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/163) | directory, API upload, and IMAP mail-rule ingestion measured on synthetic fixtures; stored originals and retained server message matched SHA-256 evidence | [#121](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/121), [#140](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/140), [#163](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/163) MERGED | [ingestion evidence](../../benchmarks/ingestion-evidence.md), [email evidence](../../benchmarks/email-evidence.md), [IMAP retention evidence](../../benchmarks/mail-rule-imap-evidence.md) |
| Paperless V0-3 manifests/provenance | [#90](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/90) (CLOSED) | [#63](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/63) | P2 | none | RELEASED | merged PR #119 | WF-04/WF-07 manifest library plus ingest ledger landed as code | [#119](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/119) MERGED | see [#119](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/119) |
| Paperless V0-4 Tesseract baseline | [#91](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/91) (CLOSED) | [#63](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/63) | P2 | none | RELEASED | merged PR #122 | stack Tesseract baseline measured on the smoke corpus per PR #122 record | [#122](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/122) MERGED | see [#122](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/122) |
| Paperless V0-5 backup/restore and egress | [#92](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/92) (CLOSED; tracker refresh at `c340ef3`) | [#63](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/63) | P2 | offline evidence merged at PR #123 (partial); full verification remains in the ticket | RELEASED (closed at tracker refresh) | merged PR #123 | backup/restore plus offline evidence recorded as partial, not closure | [#123](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/123) MERGED | see [#123](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/123); heavy benchmark deferral note in section 5 |
| Paperless V0-6 isolation tests | [#93](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/93) (OPEN; tracker refresh at `c340ef3`: live embedder evidence via PR #189 merge `1f21b6d`, `benchmarks/isolation-live-evidence-93.md`; test5 PASS-refused live, test6 importer FAIL-observed inherited, test8 generic FAIL-observed by design, `all_nine_refused=false`) | [#63](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/63) | P2 | partial at PR #127; fail-closed proof across deployments remains | REVIEW (partial; ticket OPEN) | merged PR #127, PR #189 | WF-13 isolation negative tests landed as partial evidence | [#127](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/127), [#189](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/189) MERGED | see [#127](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/127) and `benchmarks/isolation-live-evidence-93.md` |
| Paperless V0-7 connector | [#94](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/94) (CLOSED; tracker refresh at `c340ef3`) | [#63](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/63) | P2 | WF-09 connector contract ([#72](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/72) CLOSED) | RELEASED (closed at tracker refresh) | none recorded in waves A-L | none recorded | none | contract only |
| Paperless V0-8b full benchmark | [#95](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/95) (CLOSED; tracker refresh at `c340ef3`) | [#63](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/63) | P3 | defer until admission/storage-safety gates (section 5) | RELEASED (closed at tracker refresh) | merged PR #130 | full 240-document corpus plus stack baseline recorded as partial | [#130](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/130) MERGED | see [#130](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/130) |
| Paperless P1 signature/PEC classes | [#96](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/96)-[#100](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/100) (all CLOSED; tracker refresh at `c340ef3`) | [#63](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/63) | P3 | V0 foundation stable first | RELEASED (closed at tracker refresh) | none recorded in waves A-L | none recorded | none | six P1 tickets listed by WF-16 ([#79](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/79) CLOSED) |
| Paperless downstream classes | [#101](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/101), [#102](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/102), [#103](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/103) (all CLOSED; tracker refresh at `c340ef3`) | [#63](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/63) | P3 | generic contracts stabilize before APT downstream spec; WF-10 gate for media | RELEASED (closed at tracker refresh) | none recorded in waves A-L | none recorded | none | APT work stays in its separate downstream repository (section 5) |

## 2. Map #19 reconciliation (H00-H16)

[#19](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/19)
is **OPEN** with 17 sub-issues read: 4 CLOSED ([#20](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/20)
H00, [#21](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/21)
H01, [#29](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/29)
H09, [#30](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/30)
H10) and **13 OPEN** ([#22](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/22)
H02, [#23](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/23)
H03, [#24](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/24)
H04, [#25](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/25)
H05, [#26](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/26)
H06, [#27](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/27)
H07, [#28](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/28)
H08, [#31](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/31)
H11, [#32](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/32)
H12, [#33](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/33)
H13, [#34](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/34)
H14, [#35](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/35)
H15, [#36](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/36)
H16). The map destination - merged docs plus a final report proving gains on
an optimized host configuration - is not met: no gated host change from
waves D-K was applied, and the before/after execution is design-only
([optimization-benchmark.md](optimization-benchmark.md), Wave L). The map
must stay open.

| Ticket | Original acceptance (gist) | Today | Evidence | Gap class |
|---|---|---|---|---|
| H00 [#20](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/20) CLOSED | timestamped inventory, stale refs corrected, double-count fixed, NOT VERIFIED listed | Closed before this session; [host-optimization-audit.md](host-optimization-audit.md) remains the reconciled inventory | audit doc | already closed; no action proposed |
| H01 [#21](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/21) CLOSED | budget table summing to at most physical RAM, double counting corrected, per-recommendation rollback | Closed before this session; budget carried forward in [memory-and-swap-policy.md](memory-and-swap-policy.md) | memory-and-swap-policy doc | already closed; implementation tickets H02/H03/H13 stay open below |
| H02 [#22](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/22) OPEN | per-guest recommendation with baseline/target, balloon policy per class, rollback values | Proposal delivered (Wave E); every resize `WAITING APPROVAL`, nothing applied | [guest-rightsizing.md](guest-rightsizing.md), PR #125 | design-complete candidate (see closure note); runtime gap: no resize executed |
| H03 [#23](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/23) OPEN | one recommended configuration with numbers, H16 benchmark entries, exact rollback | Measured analysis delivered (Wave F): occupancy near 100% with near-zero traffic; recommended config is proposal text only | [memory-and-swap-policy.md](memory-and-swap-policy.md), PR #126 | runtime gap explicit: no swap/sysctl change applied |
| H04 [#24](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/24) OPEN | ARC/L2ARC/SLOG recommendation with numbers, host ARC cap decision, read-only benchmark evidence | Read-only baseline delivered (Wave D) with ranked caps; samples were 26-94 s apart, the hoped 10-minute re-sample is `NOT RUN` | [truenas-arc-analysis.md](truenas-arc-analysis.md), PR #124 | runtime gap explicit: no tunable/pool change; spaced re-sample still owed |
| H05 [#25](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/25) OPEN | usage and growth projection, ranked space-recovery options, I/O tuning recommendation **with measurements** | Usage reconciled and options decided (Wave I); I/O tuning measurement is `NOT RUN`, `fstrim` `NOT RUN` by design | [thin-pool-reconciliation.md](thin-pool-reconciliation.md), PR #131 | not closable: a named acceptance item (measured I/O tuning) is unmet |
| H06 [#26](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/26) OPEN | dependency graph with every cycle named, restore drill procedure with checks, off-host copy decision | Graph delivered ([backup-inventory.md](backup-inventory.md)); drill executed once PASS (Gate 2B); verify job configured, never run; **off-host copy decision still unmet** - no independent destination exists (OPS-05 BLOCKED) | [pbs-restore-drill.md](pbs-restore-drill.md) sections 6/8/9/10, [independent-backup-destination.md](independent-backup-destination.md) | not closable: off-host decision open, verify execution `NOT RUN`, stale lock still present until its own gate |
| H07 [#27](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/27) OPEN | policy spec with thresholds/hysteresis/fail behavior, cross-linked implementation ticket, simulation with recorded audit numbers | Spec delivered with 27 vectors; implementation merged off-by-default in owning [PR #17](https://github.com/darkrei08/pi-extensible-workflows/pull/17) (2026-12-10) with admission tests 10/10; simulation replay of the audit snapshot is recorded as not possible and live `dry_run` log validation is `NOT RUN` | [agent-admission-control.md](agent-admission-control.md), [PR #17](https://github.com/darkrei08/pi-extensible-workflows/pull/17) | not closable: simulation and live `dry_run` validation acceptance unmet; production activation `WAITING APPROVAL` (separate gate) |
| H08 [#28](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/28) OPEN | bounded retention values with rationale, cache-vs-leak distinguished, no prune executed | Classification delivered (Wave G), proposals P1-P8 `WAITING APPROVAL`, no prune executed | [retention-classification.md](retention-classification.md), PR #128 | design-complete candidate (see closure note); runtime gap: no bound applied |
| H09 [#29](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/29) CLOSED | each script traced upstream, per-script verdict, keep-list dependencies | Closed before this session; [community-scripts-audit.md](community-scripts-audit.md) | audit doc | already closed |
| H10 [#30](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/30) CLOSED | version inventory, per-feature keep/remove with security impact, no live change | Closed before this session; [proxmenux-audit.md](proxmenux-audit.md) | audit doc | already closed |
| H11 [#31](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/31) OPEN | metric list mapped to acceptance criteria, footprint/security notes, install plan with rollback | Collector slice deployed and verified (Gate A/Wave B) and [#55](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/55) CLOSED; exporter scope (node/PVE/ZFS/NFS exporters) not installed and not fully mapped | [disk-health-deployment-evidence.md](disk-health-deployment-evidence.md), PR #118 | runtime gap explicit: minimum telemetry beyond the collector is still a proposal |
| H12 [#32](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/32) OPEN | config diff with `sshd -t` validation, throughput measured before/after, recovery procedure | Read-only assessment delivered (Wave J); throughput remains `NOT VERIFIED`; no config diff applied | [ssh-network-assessment.md](ssh-network-assessment.md), PR #132 | not closable: before/after throughput and validated diff unmet |
| H13 [#33](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/33) OPEN | recommendation with host measurements, KSM decision with measured sample, thermals visible or `NOT VERIFIED` | Assessment delivered (Wave H/Ticket H): governor/EPP and KSM samples measured, thermals visible; candidate changes text only `WAITING APPROVAL` | [cpu-ksm-assessment.md](cpu-ksm-assessment.md), PR #129 | design-complete candidate (see closure note); runtime gap: no governor/KSM trial executed, no idle sample |
| H14 [#34](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/34) OPEN (tracker refresh at `fefc5f2`: layout A-E landed `3118161`; SATA link re-verified live 2026-12-11 ata3=1.5Gbps, suspect serial ZL283M14 CRC 7570 media=0, physical window plan exists; NFS measured live vers=4.2 rsize/wsize=1048576 on 5 mounts) | layout options with trade-offs and one recommendation, NFS mount review, SATA link-speed finding confirmed | Layout A-E delivered (`3118161`, [ssh-network-assessment.md](ssh-network-assessment.md) H14 section) with NFS classes; SATA finding stays partial - the 3.0 Gbps sysfs limit proved read-only and no cable/backplane isolation was completed in waves A-L | [ssh-network-assessment.md](ssh-network-assessment.md), [ata3-3gbps-test-evidence.md](ata3-3gbps-test-evidence.md) | runtime gap explicit: SATA root-cause confirmation still open under its own gates |
| H15 [#35](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/35) OPEN (tracker refresh at `fefc5f2`: offline authoring merged PR #133; real-host PBS readback PASS native JSON 2026-12-11, include_role tag fix and offline fixtures added this pass) | role layout one task per path, `--check` output **on the real host** with no unexpected changes, secrets out of repo | Offline authoring and local validation done (Wave K); real-host `--check --diff` is `NOT RUN` by ticket boundary | [ansible-automation.md](ansible-automation.md) Ticket K, PR #133 | not closable: a named acceptance item (real-host check output) is unmet |
| H16 [#36](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/36) OPEN (tracker refresh at `c340ef3`: busy-window peaks recorded 2026-12-11, quiet-host P0 NOT RUN) | same commands/conditions before/after table, every claim measured, remaining fog listed | Coherent design delivered (Wave L): dated baseline, profiles P0-P4, protocol; busy-window P0 executed 2026-12-11 (labelled busy-window, not quiet-host); quiet-host P0 `NOT RUN`, every other arm `NOT RUN`, boot time `NOT RUN` | [optimization-benchmark.md](optimization-benchmark.md), PR #134 | not closable: execution is the ticket, and it has not run |

### Closure recommendations (master decides; nothing closed here)

No **unconditional** closure is recommended. Three tickets meet their
acceptance text as written at design level, with the runtime application
explicitly deferred to separate gated units; the master may close them as
design-complete only if that distinction is recorded on the ticket:

1. H02 [#22](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/22) - per-guest recommendations, balloon policy, and rollback values in [guest-rightsizing.md](guest-rightsizing.md) (PR #125). Runtime gap: no resize applied.
2. H08 [#28](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/28) - bounded values, cache-vs-leak split, and no-prune statement in [retention-classification.md](retention-classification.md) (PR #128). Runtime gap: no bound applied.
3. H13 [#33](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/33) - measured recommendation, measured KSM sample, visible thermals in [cpu-ksm-assessment.md](cpu-ksm-assessment.md) (PR #129). Runtime gap: no trial executed.

Every other open H-ticket has at least one named acceptance item that is
`NOT RUN`, `NOT VERIFIED`, or `WAITING APPROVAL` today (H03 application,
H04 spaced re-sample/application, H05 measured I/O tuning, H06 off-host
copy and verify execution, H07 simulation/live `dry_run` validation, H11
exporter install, H12 before/after throughput, H14 SATA confirmation,
H15 real-host check, H16 execution).

### Historical assumptions superseded by waves A-L

- **Thin-pool 81.95% reading (2026-12-08): not reproduced.** Every reproduced
  reading in [thin-pool-reconciliation.md](thin-pool-reconciliation.md) is
  about 75% data with 2.66% metadata; the 81.95% figure is `NOT VERIFIED`
  and excluded from trends. VG free stayed 8.00 GiB throughout - a pool
  statement, not a VG statement.
- **Discard path:** the pool layer is ready (`discard_passdown`, mode
  `passdown`), but the guest/host-config layer is broken for the running
  LXC class (discard unspecified, no discard mounts) and only partial for
  the NAS-VM class. "Enable discard" is therefore a per-class gated ticket,
  not a pool switch. See [thin-pool-reconciliation.md](thin-pool-reconciliation.md) decision row 1.
- **KSM steady state:** KSM is not in a steady sharing state. Wave H
  observed `run=0` inside a `ksmtuned` 0/1 oscillation with a retained
  sharing stock (pages_sharing flat across on-phases). Any KSM benefit claim
  must be measured over a full oscillation window, not a single sample.
- **ARC saturation guesses:** ARC is not saturated. Wave D measured overall
  hit 99.84% with size below its target; the weak class is L2ARC byte
  return (7.9%: 26.27 GiB read back per 331.70 GiB written since boot), not
  ARC capacity. Ranked ARC caps in [truenas-arc-analysis.md](truenas-arc-analysis.md)
  replace saturation speculation.
- **Swap thrash framing:** 16 GiB disk swap is about 99.99% occupied but
  swap traffic measured near zero in Wave F. Occupancy, not thrashing, is
  the condition; the >2 h cumulative full-PSI stall total is past evidence
  with no timestamp attribution to current windows.
- **PBS verify "run once" expectation:** Gate 2A configured exactly one
  weekly job and ran no verification (PBS 4.2.14 offers no single-snapshot
  scope; a full-datastore scan was deliberately not forced). "Configured"
  must never be reported as "verified" - 0 snapshots verified at last read.
- **Admission implementation status (corrected):** [optimization-benchmark.md](optimization-benchmark.md)
  (Wave L) states admission is "implemented off-by-default in its owning
  repo (per Ticket L brief)"; the OPS-20 evidence status in
  [agent-admission-control.md](agent-admission-control.md) predates that
  owning implementation. The discrepancy is resolved externally: darkrei08/pi-extensible-workflows
  [PR #17](https://github.com/darkrei08/pi-extensible-workflows/pull/17)
  MERGED 2026-12-10 ("feat(core): opt-in Pi-Herdr resource admission
  control in FairAgentScheduler") implements the [#27](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/27)
  spec (27 vectors encoded, admission tests 10/10, structured decision
  log), OFF BY DEFAULT. Production activation is a separate gate and is
  `WAITING APPROVAL`; live `dry_run` log validation is `NOT RUN`, the
  installed package in this session was NOT replaced, and no host
  admission log exists. Follow-ups (priority ordering, cross-process lock
  in pi-herdr-orchestration, live `dry_run` validation) live on owning
  [#16](https://github.com/darkrei08/pi-extensible-workflows/issues/16).
  The earlier spec-only reading is superseded.
- **Map #19 body claim that #6 was "mapped and closed":** [#6](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/6)
  reads OPEN in this pass (section 4). The #19 "Out of scope" line is stale.

## 3. Map #38 reconciliation

[#38](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/38)
is **OPEN**. At `c340ef3` (tracker refresh, verified via `gh`): the waves A-L sub-issue read below is historical; #46 HL-30 now reads CLOSED, #50 HL-00b stays OPEN, #81 is CLOSED (survey merged `3205a80`, gates G-81-A/B not applied), #83 stays OPEN (roadmap merged `a4f4940`, inventory NOT VERIFIED, OPS-05 BLOCKED). The historical waves A-L read was: 11 sub-issues, 9 CLOSED (#39-#45, #47, #48) and 2 OPEN (#46 HL-30, #50 HL-00b). The destination (stable host, verified backups, standardized
Docker, redundant DNS/access, ThinkCentre reactivated, recorded Kubernetes
decision) is not met on any runtime axis; the planning decisions are all
recorded.

- **#46 HL-30 (tracker refresh at `c340ef3`: CLOSED via `gh`; the guest-internal-gap text below is the historical waves A-L read).** The inventory merged
  ([backup-inventory.md](backup-inventory.md)): every host-level job is
  listed with owner/target/schedule/retention and no secrets recorded.
  What remains open is exactly the application-native layer: per-guest
  dump jobs inside guests are `NOT VERIFIED`, Forge backups are excluded
  by boundary, and restore evidence existed only as `NOT RUN` until the
  single Gate 2B small-guest drill. The ticket's own map note ("tracked
  under [#26](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/26)")
  still holds - application-native coverage is the [#26](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/26)/[#46](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/46) shared gap, not a completed item.
- **#50 rename not executed.** [#50](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/50)
  is OPEN (`ready-for-human`); the HL-00 inventory ([#39](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/39)
  CLOSED, [repository-rename-gate.md](repository-rename-gate.md)) is
  complete, and the repository still resolves under its old name. No
  worktree, session-key, or Engram-identity step was taken in waves A-L.
- **#81 DNS repair readiness (tracker refresh at `c340ef3`: CLOSED, survey merged `3205a80`, gates G-81-A/B not applied).** [#81](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/81)
  is CLOSED. Gate 3 proved the configured secondary has no answering host
  (a Technitium-named guest exists but is stopped and DHCP-addressed, so
  starting it would not guarantee the configured address). The smallest
  reversible proposal - one gated guest start plus address pinning as a
  separate reviewed change, primary untouched - exists in
  [gate3-readonly-inventory.md](gate3-readonly-inventory.md) OPS-24 and was
  not executed. Technitium migration remains gated behind a working
  secondary ([dns-architecture.md](dns-architecture.md)).
- **#82 Tailscale absent on host.** [#82](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/82)
  is CLOSED as a readiness inventory (OPS-25, PR #116). It records no
  Tailscale client on the PVE host (binary absent, service inactive) and
  a pre-existing guest-local enrolment whose traffic intent is
  `NOT VERIFIED`. Headscale deferral and the ThinkCentre second-router
  position from HL-50 ([#48](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/48)
  CLOSED) are unchanged; installation remains a separate approval.
- **#83 ThinkCentre absent, BLOCKED (tracker refresh at `c340ef3`: roadmap merged `a4f4940` in [thinkcentre-roadmap-83.md](thinkcentre-roadmap-83.md), inventory NOT VERIFIED, OPS-05 stays BLOCKED).** [#83](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/83)
  is OPEN (OPS-26, PR #117). The hardware is currently absent; every
  component fact is `UNKNOWN`, and the roadmap ranks the independent
  backup target first. OPS-05 (independent destination) stays BLOCKED and
  does not unblock by itself.
- **OPS-22 / Docker Compose:** no separate OPS-22 issue was located by
  title search in this pass (`NOT VERIFIED` as an issue number). The
  governing position is HL-20 ([#45](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/45)
  CLOSED): keep Dockhand, Compose + Git + Ansible stay the source of
  truth, no second controller. Compose-standard detail (naming, update
  policy/Renovate) is still listed in [#38](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/38)
  "Not yet specified" - a decision gap, not an execution gap.
- **Backrest/Restic:** design-complete, production-blocked. The synthetic
  restic pilot passed offline; the native-restic-vs-Backrest comparison
  and the gated deploy steps are recorded in
  [backup-recovery-preparation.md](backup-recovery-preparation.md). No
  production repository was initialized, because the independent
  destination and key escrow do not exist yet
  ([independent-backup-destination.md](independent-backup-destination.md):
  "No verified independent destination exists today; OPS-05 remains BLOCKED").
- **Technitium/DNSWeaver:** architecture decided ([#47](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/47)
  CLOSED; [dns-architecture.md](dns-architecture.md) targets Technitium
  native clustering with `dnsweaver` for records), nothing deployed. The
  stopped Technitium-named guest is a candidate host only after the
  [#81](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/81)
  gate. Note the spelling in repo docs is `dnsweaver`.
- **Garage:** no change. A Garage store created solely for backup was
  rejected while there is no S3 need; the pre-existing Garage instance's
  physical independence and capacity remain `NOT VERIFIED` (never entered).
- **Clustering/Kubernetes:** still priority 07 in [#38](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/38),
  with an explicit "implementing Kubernetes now" out-of-scope line. No
  go/no-go decision was recorded in waves A-L; the DNS doc adds that
  Kubernetes must not be added just for DNS redundancy.

## 4. Map #6 reconciliation (OPNsense/VLAN)

[#6](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/6)
reads **OPEN** in this pass, with every linked decision ticket closed:
[#7](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/7)-[#16](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/16)
and [#18](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/18)
all CLOSED (the sub-issue list exposes [#7](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/7)-[#13](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/13);
[#14](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/14),
[#15](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/15),
[#16](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/16),
[#18](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/18)
are linked from the map body decisions). Dependencies are unchanged by
waves A-L:

- Backup exists **locally only**: the PBS target shares the single-host
  failure domain ([backup-inventory.md](backup-inventory.md)); the one
  executed restore (Gate 2B) proves restore inside that domain, not
  independence. An OPNsense VM backup/restore item is still listed under
  [#6](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/6)
  "Not yet specified", and no independent target exists to receive it.
- The PVE firewall is **disabled** (recorded in the Wave J assessment,
  [ssh-network-assessment.md](ssh-network-assessment.md)); the [#16](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/16)
  per-VLAN policy is a design for a future OPNsense, not a live ruleset.
- **OPNsense is NOT deployed, by design.** [#6](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/6)
  is planning-only ("no live change to the ISP router, Google Nest mesh,
  or Proxmox bridges from this map"); waves A-L changed nothing on the
  network path, and the switch/AP hardware decision ([#11](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/11),
  [#13](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/13))
  remains a purchase/placement decision, not an executed migration.

## 5. Map #63 reconciliation (Document Intelligence / Paperless)

[#63](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/63)
is **OPEN** with all 16 Wayfinder sub-issues CLOSED
([#64](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/64)-[#79](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/79)):
ownership, capability baseline, plugin matrix, ingestion/provenance
contracts, inference selection, extraction routing, connector/media/cloud/
isolation/licence decisions, and the WF-16 roadmap are all decided in
`docs/document-intelligence/`. The implementation range
[#87](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/87)-[#103](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/103)
reads today as follows:

| Class | Issues | State as read |
|---|---|---|
| Closed implementation | [#87](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/87) V0-1 scaffold, [#88](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/88) V0-8a harness, [#90](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/90) V0-3 manifests, [#91](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/91) V0-4 Tesseract baseline | CLOSED |
| Runtime validation | [#89](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/89) V0-2 ingestion paths | CLOSED (tracker refresh at `c340ef3`; evidence note merged at PR #121) |
| Backup / egress proof | [#92](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/92) V0-5 | CLOSED (tracker refresh at `c340ef3`; evidence merged at PR #123) |
| Isolation | [#93](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/93) V0-6 | OPEN (live embedder evidence via PR #189 merge `1f21b6d`; test5 PASS-refused live, test6 importer FAIL-observed inherited, test8 generic FAIL-observed by design, `all_nine_refused=false`) |
| Connector | [#94](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/94) V0-7 Tier T | CLOSED (tracker refresh at `c340ef3`) |
| Benchmark | [#95](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/95) V0-8b full 240-document | CLOSED (tracker refresh at `c340ef3`; partial at PR #130) |
| Signature / PEC (P1, optional AI-adjacent) | [#96](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/96)-[#100](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/100) | CLOSED (tracker refresh at `c340ef3`) |
| Downstream / deferral records | [#101](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/101) APT-SPEC, [#102](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/102) MEDIA-V02, [#103](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/103) WF11-FU | CLOSED (tracker refresh at `c340ef3`) |

Merged foundation: PR [#104](https://github.com/darkrei08/proxmox-remote-operations-playbook/pull/104)
(V0-1 pinned Compose scaffold plus benchmark foundation, [#87](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/87)/[#88](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/88)),
then PRs #119-#123, #127, #130 for the partials above. **Separation is
preserved:** institutional APT work is *not* merged into this repository -
[#101](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/101)
is a downstream specification on synthetic fixtures in its own boundary,
and [#63](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/63)
notes keep the generic stack here and the APT project separate.

**Defer-heavy-benchmarks note.** The full 240-document measurement
([#95](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/95),
partial at PR #130) and any Profile A whole-stack heavy run stay deferred
until the host admission/storage-safety position is settled: admission is
implemented off-by-default in its owning repo but NOT ACTIVATED here
([agent-admission-control.md](agent-admission-control.md),
Wave C), the PBS verify job is configured but has never run and the thin
pool sits at about 75% with only 8.00 GiB VG free
([pbs-restore-drill.md](pbs-restore-drill.md) sections 9-10;
[thin-pool-reconciliation.md](thin-pool-reconciliation.md), Waves A/I).
Running a heavy OCR/benchmark load before those gates would measure a host
whose safety envelope is itself unverified; Wave L
([optimization-benchmark.md](optimization-benchmark.md)) already caps every
arm accordingly.

## 6. Reordered backlog (single dependency-aware queue)

Goal order from the brief, adjusted only where a stated dependency forces
it (marked `dep:`). Authorization needed is the gate that must open before
the next step; "none (read-only)" means the step itself needs no approval.

### P0 - data safety first

| # | Entry | Dependency | Authorization needed | Next executable step |
|---|---|---|---|---|
| 1 | Clear the stale PBS backup lock (A1) and confirm the next 02:00 run is clean ([#26](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/26)) | none for the diagnosis (done); removal is the step itself | explicit operator approval for the lock-removal unit | one gated unit: re-verify lock state read-only, remove only the stale lock, observe the following scheduled run |
| 2 | Run the configured PBS verification ([#26](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/26)/[#46](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/46)) | `dep:` entry 1 first (a locked guest's snapshot completeness is `NOT VERIFIED`), plus immediate pre-run memory re-sample (Gate 2A re-sample fell below the 8 GiB abort gate within minutes) | separate approval to execute a verification run; the scheduled 2026-12-13 05:00 run needs its own go/no-go against the gates | pre-flight gate sample pair, then the scheduled job or one bounded manual run |
| 3 | Name and verify an independent backup destination (OPS-05, [#26](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/26)/[#46](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/46)/[#83](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/83)) | operator-provided target or hardware return; currently BLOCKED with no verified candidate | target selection plus key-escrow-before-first-backup gate | pick the cheapest sufficient target from [independent-backup-destination.md](independent-backup-destination.md) tier 1 and record escrow, then stage the config bundle |

### P1 - measurability and protection

| # | Entry | Dependency | Authorization needed | Next executable step |
|---|---|---|---|---|
| 4 | Collector/notifications completion ([#31](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/31)): exporter minimum and alert delivery beyond the local journal | Wave B collector deployed (done); delivery beyond local journal is `NOT VERIFIED` | install approval for any exporter package (separate unit) | write the mapped metric list and install plan per [#31](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/31) acceptance, then approve one exporter at a time |
| 5 | Admission activation path ([#27](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/27)): propose `dry_run` activation under separate approval (implementation-status discrepancy already resolved externally by owning [PR #17](https://github.com/darkrei08/pi-extensible-workflows/pull/17), merged 2026-12-10, off by default) | `dep:` H01/H03 decisions exist (done as proposals); owning implementation merged, activation not approved | owning-repo gate for `off` to `dry_run`; `enforce` is a further separate approval; production activation `WAITING APPROVAL` | draft the `dry_run` activation proposal (live `dry_run` log validation is `NOT RUN` and tracked on owning [#16](https://github.com/darkrei08/pi-extensible-workflows/issues/16)), then enable `dry_run` logging only after approval |
| 6 | Backrest/Restic production pilot ([#26](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/26)) | `dep:` P0 entry 3 (independent destination) and escrow | deployment approval per [backup-recovery-preparation.md](backup-recovery-preparation.md) gates B1+ | tier-1 config-bundle repository on the verified target, synthetic-restic procedure replayed live |

### P2 - host optimization execution

| # | Entry | Dependency | Authorization needed | Next executable step |
|---|---|---|---|---|
| 7 | ARC trial ([#24](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/24)): spaced re-sample, then one ranked cap trial | H01 budget (done); L2ARC class is the measured weak point, not ARC size | tunable-change approval with rollback value recorded | 10-minute spaced ARC re-sample (read-only, none needed), then the gated trial |
| 8 | Right-sizing execution ([#22](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/22)) | `dep:` P0 entries 1-2 healthy (fresh backup check per guest) | per-row resize approval, backup first | execute the conservative scenario row by row, one change at a time |
| 9 | Swap/ZSWAP conditional change ([#23](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/23)) | `dep:` only if occupancy/traffic evidence turns; Wave F shows occupancy without thrash, so this is conditional, not scheduled | sysctl/module approval; never disable swap without an approved plan | re-measure swap traffic over a busy window; act only on a positive thrash finding |
| 10 | Retention bounds application ([#28](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/28)) | none for journald bounds on the docker-host guest (its own gate) | per-proposal P1-P8 approval; no automatic prune | apply the journald bound first (smallest blast radius), then re-classify |
| 11 | CPU/KSM trial ([#33](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/33)) | idle-window sample first (none exists) | sysfs/governor approval per trial arm | one idle-window sample, then a single governor or KSM arm under Wave L caps |
| 12 | Storage decisions ([#25](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/25)): per-class discard enablement, then measured I/O tuning | `dep:` pool layer ready (done); guest-class config is the broken layer | per-class storage approval; ZFS-in-guest trim question answered for the NAS class first | LXC-class discard at host config, re-read mounts/timer, one controlled trim test only if separately approved |
| 13 | SSH/network hardening ([#32](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/32)/[#34](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/34)) | console access available; open second session for any sshd reload | separate approved unit per change | key-only config diff validated with `sshd -t` in a draft, throughput measured before/after |
| 14 | Ansible real check ([#35](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/35)) | `dep:` H02/H03/H04/H05 decisions exist as proposals (done); real run needs an operator inventory outside the repo | first real `--check --diff` is its own approved unit | syntax-check (done offline), then one real-host check-mode run with diff review |
| 15 | Benchmark execution ([#36](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/36), profiles P0-P4) | `dep:` entries 7-14 arms must be applied one at a time first; quiet-host window required | none for measurement itself once a change is approved/applied; abort caps from Wave L govern | baseline re-sample at pre-flight, then per-profile before/after runs |
| 16 | DNS secondary repair ([#81](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/81)) | none (proposal exists); Technitium migration depends on this succeeding | gate to start exactly one stopped guest, address pin as a separate reviewed change | execute the gated proposal in [gate3-readonly-inventory.md](gate3-readonly-inventory.md) OPS-24, primary untouched |

### P3 - evolution, only when justified

| # | Entry | Dependency | Authorization needed | Next executable step |
|---|---|---|---|---|
| 17 | Docker Compose standardization detail ([#38](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/38) "Not yet specified"; HL-20 [#45](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/45) CLOSED) | platform decision done | none for the written standard | record the Compose standard (naming/update policy) as a docs decision |
| 18 | Repository rename ([#50](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/50)) | HL-00 inventory done; dependent sessions quiesced | explicit operator approval (ticket is `ready-for-human`) | execute the [#50](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/50) scope in order, worktrees repaired, rollback rehearsed |
| 19 | Tailscale pilot ([#82](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/82) CLOSED readiness) | `dep:` DNS position stable (entry 16) so split-DNS cannot break the primary | install/join approval; pilot acceptance tests defined in [tailscale-readiness.md](tailscale-readiness.md) but not run | one placed pilot node under the written non-goals, acceptance tests executed |
| 20 | Paperless runtime validation ([#89](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/89)-[#95](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/95)) | scaffold/benchmark foundation merged (done); #89/#92/#94/#95 CLOSED at tracker refresh `c340ef3`; #93 OPEN, heavy runs deferred per section 5 | runtime/boot approval per remaining ticket gates | complete [#93](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/93) residual proofs (test6 importer and test8 generic FAIL-observed) |
| 21 | ThinkCentre-dependent roles ([#83](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/83)) | `dep:` hardware physically returns; disk-health-before-data gate | OS install and data-transfer approvals per role | component inventory (no serials published), then the ranked role decision |
| 22 | Garage/clustering/Kubernetes ([#38](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/38) priority 07) | `dep:` an actual S3 need (Garage) or a recorded clustering go/no-go after P0-P2 stability | separate go/no-go decision; nothing authorized | record the go/no-go with reasons; default remains Compose-on-Proxmox |

## 7. Appendix - PROPOSED map comments (master posts; not posted here)

Each text below is ready to paste. None was posted by this ticket.

### PROPOSED comment for #19

```markdown
Reconciliation against waves A-L (docs/proxmox/optimization-reconciliation.md):

- Sub-issues: 4 closed (H00, H01, H09, H10), 13 open (H02-H08, H11-H16).
- Verified runtime this session: disk-health collector deployed (Gate A),
  PBS weekly-verify configured (never run), one Gate 2B restore PASS
  (one-time approval, small-guest class only).
- Root cause found for the backup "job errors": one stale backup lock from
  2026-12-08; lock removal is still a separate gate (P0 in the backlog).
- Design-complete, runtime not applied: H02/H03/H04/H08/H13 assessments and
  H15 offline Ansible, H16 benchmark design. Closure candidates at design
  level (master decides): H02, H08, H13 - details in the reconciliation.
- Superseded: 81.95% thin reading (not reproduced, ~75% everywhere), discard
  (pool ready, guest layer broken per class), KSM steady state (ksmtuned
  oscillation), ARC saturation (99.84% hits; L2ARC return is the weak class).

Next P0 queue: stale-lock unit, verify execution under fresh gates,
independent destination decision. Map stays open: no gated host change from
waves D-K has been applied and H16 execution has not run.
```

### PROPOSED comment for #38

```markdown
Reconciliation against waves A-L (docs/proxmox/optimization-reconciliation.md):

- Sub-issues: 9 closed, 2 open here (#46 HL-30, #50 HL-00b rename).
- #46 stays open by design: host-level inventory merged, application-native
  guest dumps still NOT VERIFIED; the only executed restore is the single
  Gate 2B drill under #26.
- #50 rename not executed; inventory complete, awaiting operator approval
  while dependent sessions run.
- #81 (OPS-24) open: configured secondary has no answering host; the gated
  one-guest repair proposal exists and was not executed. Technitium stays
  behind a working secondary.
- #82 (OPS-25) closed as readiness: no Tailscale client on the PVE host.
- #83 (OPS-26) open and BLOCKED: ThinkCentre absent, roadmap only; OPS-05
  independent destination still blocked, Backrest/Restic production pilot
  therefore not started.
- Garage-for-backup remains rejected without an S3 need; Kubernetes remains
  priority 07 with no go/no-go recorded.
```

### PROPOSED comment for #6

```markdown
Reconciliation against waves A-L (docs/proxmox/optimization-reconciliation.md):

- This map reads OPEN with all linked decision tickets closed
  (#7-#16, #18). Note map #19 describes #6 as closed; that line is stale.
- Dependencies unchanged by waves A-L: backups exist only inside the
  single-host failure domain (Gate 2B proved one local restore, not
  independence), the PVE firewall is disabled (Wave J), and OPNsense is
  NOT deployed - by this map's planning-only design.
- Remaining "not yet specified" items stand: OPNsense VM backup/restore,
  monitoring/alerting, rollback triggers. The first needs an independent
  target that does not exist yet (OPS-05 blocked under #38/#83).
- No network change was made or is proposed here; switch/AP hardware
  (#11/#13) remains a placement decision.
```

### PROPOSED comment for #63

```markdown
Reconciliation against waves A-L (docs/proxmox/optimization-reconciliation.md):

- All 16 Wayfinder sub-issues (#64-#79) closed; map stays open for
  implementation.
- Merged: V0-1 scaffold + benchmark foundation (#104; #87, #88 closed),
  #90 manifests (#119), #91 Tesseract baseline (#122).
- #89 acceptance evidence merged in PRs #121, #140, and #163; #89/#92/#94/#95
  and #96-#103 are CLOSED at tracker refresh `c340ef3`. #93 isolation stays
  OPEN (PR #127 partial; live embedder evidence PR #189 merge `1f21b6d`).
- Heavy benchmarks stay deferred until admission/storage-safety gates
  settle (Wave C admission is implemented off-by-default in its owning
  repo but NOT ACTIVATED here, activation `WAITING APPROVAL` and live
  `dry_run` validation `NOT RUN`; PBS verify configured but never
  run; thin pool ~75% with 8.00 GiB VG free - Waves A/I/L).
- APT separation unchanged: #101 is a downstream spec on synthetic
  fixtures; no institutional work is merged into this repository.
```

## Verification of this document

Recorded by the producing ticket (see its report for the full NOT RUN
list): CONTRIBUTING.md Markdown relative-link check, `git diff --check`,
and `bash scripts/checks/privacy-scan.sh docs/proxmox/optimization-reconciliation.md docs/proxmox/README.md`.
GitHub was read with `gh issue view` / `gh issue list` / sub-issue reads
only; no comment, edit, or close was performed by this ticket.
