# ThinkCentre readiness roadmap (OPS-26, issue #83)

- Date: 2026-12-10 (source-document dates below; this is a documentation-only pass)
- Ticket: GitHub issue #83 (OPS-26). Status: **roadmap only**.
- Hardware status: **the ThinkCentre is currently ABSENT. The inventory
  cannot be completed until it returns. No serial numbers are ever recorded**
  (component level only, per #83).
- Method: `gh issue view 83` plus the recorded mentions in
  [independent-backup-destination.md](independent-backup-destination.md)
  (Ticket E), [dns-architecture.md](dns-architecture.md),
  [tailscale-audit.md](../remote-access/tailscale-audit.md),
  [gate3-readonly-inventory.md](gate3-readonly-inventory.md) (OPS-24/#81),
  and [pbs-restore-drill.md](pbs-restore-drill.md). No host was contacted
  for this document. Anything not in those sources is `UNKNOWN` /
  `NOT VERIFIED` below; no specification is invented.

## 1. Hardware inventory: recorded facts only

Sources dated 2026-12-10 unless stated. "Recorded" means a value actually
written in a repo document, with its source class.

| Item | Value | Source |
|---|---|---|
| Existence / availability | Absent now; "does not unblock OPS-05 by itself"; roadmap only | #83; [independent-backup-destination.md](independent-backup-destination.md) 2026-12-10 |
| Ownership / cost | Already owned ("Yes (already owned)", EUR 0 row) | [independent-backup-destination.md](independent-backup-destination.md) Ticket E matrix |
| Physical role claimed in target designs | "Second physical host" / "separate physical host", independent of the `<pve-node>` failure domain *when it returns* | [dns-architecture.md](dns-architecture.md) 2026-12-10; [tailscale-audit.md](../remote-access/tailscale-audit.md) 2026-12-10 |
| Present during audits | Not present during the Tailscale audit; not entered/inspected in any cited pass | [tailscale-audit.md](../remote-access/tailscale-audit.md) section 2 |
| Model | `UNKNOWN` in the Proxmox/Tailscale/backup sources above | — |
| CPU | `UNKNOWN` | — |
| RAM | `UNKNOWN` | — |
| Disks (internal/external, capacity, health, interface) | `UNKNOWN`; capacity "Unknown until inventory (component level, #83)" | Ticket E matrix |
| NIC(s) (count, speed, link) | `UNKNOWN` | — |
| Power / PSU / adapter | `UNKNOWN` | — |
| Always-on behaviour | Open question, explicitly undecided: "Whether the ThinkCentre is always on. A standby that is off is not a standby." | [tailscale-audit.md](../remote-access/tailscale-audit.md) section 5 |
| Thermals / acoustics / placement in room | `UNKNOWN` | — |
| OS / firmware currently on disk or BIOS config | `UNKNOWN` | — |
| Network placement (switch, VLAN/subnet, drop) | `UNKNOWN` | — |
| Age, warranty, prior use | `UNKNOWN` | — |

### Quarantined cross-reference - do NOT transfer

A repo-wide search finds one other ThinkCentre specification, in
[hardware-profiles.md](../document-intelligence/hardware-profiles.md)
Profile A, dated 2026-12-10: Lenovo ThinkCentre M70q Gen 4, Intel
Core i5-13400T (10c/16t), 16 GB DDR4-3200 single-channel, WD SN740
512 GB NVMe, 1 TB USB volume, Windows 11 Pro. Its own evidence class is
**SUPPLIED** (operator brief 2026-12-10), **not** measured, and Profile A
is described there as an APT workstation. **No source links Profile A to
the absent second host in the Proxmox documents.** The linkage is
`NOT VERIFIED`: do not use those figures for any capacity, power, thermal
or suitability decision for this roadmap. They are recorded here only so
the transfer error is visible.

## 2. Ranked candidate roles

Decision criteria, applied to every role: (i) does it remove a currently
BLOCKED or single-point condition with evidence today; (ii) what must be
`UNKNOWN` to become verified before it is safe; (iii) sequencing gates
already recorded in other tickets. Power/thermal, disk health and network
placement are `UNKNOWN` for all roles (section 1), so no role can be
promoted on assumed mini-PC characteristics - none are asserted here.

### (a) Independent backup target for OPS-05 - RANK 1, wins if only one role is feasible

Rationale: OPS-05 is BLOCKED solely because no destination independent of
the `<pve-node>` failure domain has been named (Ticket E). Ticket E
already places the returning ThinkCentre in exactly this row: already
owned (EUR 0), independent when it returns, blocked only until hardware
return + #83 verification. Tier 1 (config-only, order 1-10 GB repo) is
the smallest sufficient step and breaks both recorded recovery cycles;
tier 2 (~5-25 GB planning range) follows only after tier 1 is verified.
The Garage-on-`<s3-host>` alternative still has `NOT VERIFIED` placement
and capacity, so the ThinkCentre is the only already-owned candidate
whose independence is structural rather than to be proven by probing an
unentered host. **If only one role proves feasible after the day-1
checks (section 5), this is the winner**, because it is the only ranked
role that unblocks a BLOCKED ticket instead of improving a working one -
provided its disk-health and encryption/escrow gates pass.

### (b) Secondary DNS resolver physical host - RANK 2

Rationale: [dns-architecture.md](dns-architecture.md) names the target
explicitly - Technitium secondary "on a second physical host (the
ThinkCentre when it returns)" with native clustering (#47). Gate 3
(OPS-24/#81) records why a host is needed at all: the configured
secondary has no live host (UDP timeout, TCP unreachable, neighbour
FAILED), and two resolvers on the same Proxmox host protect against a
service crash, not a hypervisor/host failure. Honest comparison against
the cheaper interim: Gate 3's smallest proposal is to start the one
stopped Technitium-named guest (1 core, 512 MiB, onboot yes; identifier
redacted in that document) under a separate gate, optionally pinning its
address in a further reviewed change. That needs no hardware return and
no OS install, but it stays inside the `<pve-node>` failure domain, its
inside state is `NOT VERIFIED`, it is DHCP-addressed (so starting it does
not guarantee the configured secondary address), and why it stopped is
`NOT VERIFIED`. Sequence is also gated: #81 restores a working secondary
before any Technitium migration; #47 is the later target architecture;
no DNS takeover before the primary is healthy and the pilot in
dns-architecture has run. So: the stopped guest is the right *interim*
repair candidate; the ThinkCentre remains the right *target* host. It
ranks below (a) only because the interim fix does not require this
hardware, while OPS-05 does.

### (c) Monitoring / PBS satellite - RANK 3

Rationale: weakest evidence of need. [pbs-restore-drill.md](pbs-restore-drill.md)
records a configured weekly verify job and a completed restore drill on
the existing PBS container; nothing in the cited sources records a
monitoring/PBS gap that a satellite on this hardware would close, nor
which data sources it may read. A satellite is also the role most
dependent on always-on power and network placement - both `UNKNOWN` -
and it adds a second credentialed reader of backup/host state. Recorded
for completeness per #83; not recommended as the single feasible role.

Note (outside #83's ranking, recorded fact only): the Tailscale audit
also proposes the returning ThinkCentre as a second subnet router. That
role inherits the same always-on and placement unknowns and is not
ranked by this ticket.

### Winner statement

**Role (a) wins if only one is feasible**, subject to the section 4
verification. Fallback logic: if day-1 disk health or usable capacity
eliminates (a), role (b) becomes the candidate *only after* #81's
interim secondary is working (so the ThinkCentre migration is to the #47
target, not a rescue); if always-on power/network cannot be verified,
both (b) and (c) are eliminated regardless of disk state.

## 3. Per-role prerequisite checklists

Common gates for every role (from #83): OS installation, disk
initialization and any data transfer each need separate explicit
approval. Nothing below authorizes any of them.

### All roles

- [ ] Hardware physically returned; component inventory recorded (section 5), no serials
- [ ] Disk health checked **before any data lands**: `smartctl` long read (`-t long`, then `-l selftest` result) plus health/attribute read (`-H`, `-A`) per disk, via the collector-class tooling already in the repo (`scripts/proxmox/disk-health.sh` runs a `smartctl -j` snapshot (`-i`/`-A` JSON), NOT a `-t long` self-test; the long self-test remains a separate gated manual step - see [disk-health-deployment-evidence.md](disk-health-deployment-evidence.md)); a disk that cannot report SMART, or reports errors, is excluded - treating `SMART unavailable` as a pass is forbidden
- [ ] Network placement decided and recorded: switch/VLAN/subnet, static addressing plan, management reachability; placement must actually be outside the `<pve-node>` failure domain for roles (a)/(b)
- [ ] Power/thermal verified by measurement, not assumption: PSU/adapter identified, idle temperature sample, PSU/cable condition inspected, always-on expectation stated in writing (answers the Tailscale audit's open question)
- [ ] OS install approval recorded before any OS is installed or reinstalled

### Role (a) backup target, additionally

- [ ] Encryption design: restic repository encrypted at rest per Ticket E tiers; transport either the designed `sftp:` default or a local path on the destination's own machine; no plaintext tier lands first
- [ ] Key escrow recorded *before* first backup: repo password in the operator password manager plus one sealed offline copy, never beside the destination (Ticket E blockers; escrow currently `NOT VERIFIED` in place)
- [ ] Capacity evidence per disk after health gate: tier 1 (1-10 GB) first; tier 2 only after tier 1 verified; tier 3 seed (321G) is a separate decision, not implied
- [ ] SFTP/SSH access scoped to the repo directory only (forced command), if SFTP is chosen

### Role (b) secondary DNS, additionally

- [ ] #81 interim state reached first: a working secondary exists (Gate 3 proposal or equivalent), primary healthy; no DNS takeover before that. Sequence: #81 interim repair first, then any #47 migration - there is no #47-before-#81 step
- [ ] Resolver software choice follows #47/#81, not this roadmap: interim repair keeps the current working primary unchanged; the ThinkCentre hosts the *target* Technitium secondary with native clustering, `dnsweaver` owning only Docker-derived records, scoped tokens, LAN-only API (dns-architecture)
- [ ] Address plan replaces the dead configured secondary deliberately (separate reviewed change); DHCP/Tailscale split DNS move only after both resolvers answer UDP+TCP probes
- [ ] Failover test recorded: primary stopped, secondary answers; host-loss test recorded separately from service-crash test

### Role (c) monitoring/PBS satellite, additionally

- [ ] Named data sources and read-only access boundaries written before credentials exist: which hosts/APIs it may read, no PBS datastore write, no verify-job creation on the satellite without its own gate
- [ ] Alert destination and failure behaviour defined (a monitor that cannot report its own death is not evidence); overlap with the existing PBS verify job and host disk-health collector dispositioned, not duplicated silently
- [ ] Always-on power verified (section 3 common) - an intermittently powered monitor is recorded as intermittent, never as coverage

## 4. OPS-05 verification definition (BLOCKED -> VERIFIED)

OPS-05 stays **BLOCKED** until *all* of the following evidence exists for
the ThinkCentre (or another named target). This roadmap alone changes
nothing.

1. Independent failure domain demonstrated: destination storage is not
   on, behind, or dependent on `<pve-node>` (placement recorded, section 5).
2. Disk health evidence for the exact data disk(s): `smartctl` long
   self-test completed without error and attribute read recorded, dated
   before first write.
3. Encrypted write + read-back: tier-1 synthetic/config set written to
   an encrypted restic repository on the ThinkCentre and read back
   (`restic check` / restore to a scratch location) with matching
   content hashes.
4. Restore read test: at least one file/config restored from that
   repository to a system outside the ThinkCentre and verified usable.
5. Key escrow recorded: password-manager entry plus sealed offline copy
   confirmed in place (location recorded, value never in repo).

Partial completion (e.g. hardware returned, disk healthy, but no
read-back) leaves OPS-05 BLOCKED and is reported as such.

## 5. Return-of-hardware day-1 checklist (read-only first)

No OS install, no disk initialization, no data transfer on day 1.

- [ ] Photograph/record component level only: model class, CPU, RAM
      size/slots, disk count/models/capacities, NIC count, PSU/adapter
      rating. **No serial numbers in any published artifact.**
- [ ] Disk health read-only pass per disk: `smartctl -i/-H/-A` (identity
      fields recorded without serials); long self-test only under its
      own approval (it is a stress/write-adjacent operation - record the
      gate decision explicitly either way)
- [ ] NIC link check: link speed negotiated, link stable for a timed
      idle sample, MAC count recorded (NIC level, not values beyond need)
- [ ] Thermal idle sample: temperatures after a timed idle period from
      the OS's sensors if available; ambient/placement noted; fan/vent
      obstruction inspected visually
- [ ] Power state recorded: adapter/PSU identity, cable condition,
      whether the unit was stored powered-off, operator's always-on
      intention written down
- [ ] Current disk content disposition: `UNKNOWN` until read; wiping or
      initializing is a separate gate, never a day-1 default
- [ ] Failure-domain facts: where it will live, which switch/power feed,
      and whether that share anything with `<pve-node>`

## 6. Acceptance mapping for #83 and NOT VERIFIED

| #83 criterion | Status with this document |
|---|---|
| Hardware inventory recorded (component level, no serials) | **Open.** Section 1 records that no component values exist in the cited sources; the inventory itself stays open until the hardware returns and section 5 is executed. The Profile A cross-reference is quarantined, not adopted. |
| Ranked role decision with rationale | **Met by this doc** (section 2: (a) > (b) > (c), (a) wins if one role, criteria stated). Decision still contingent on day-1 disk/power/network evidence. |
| Per-role prerequisite checklist | **Met by this doc** (section 3), as a checklist to execute, not as executed checks. |
| OPS-05 stays BLOCKED until its own verification passes | **Met and restated** (section 4): OPS-05 remains BLOCKED; this roadmap unblocks nothing. |

NOT VERIFIED (open until hardware returns or a gated probe runs):
model, CPU, RAM, disks/capacity/health, NICs, power/thermal, OS/firmware
state, network placement, always-on behaviour, identity linkage to
Profile A, current disk contents, and every per-role prerequisite in
section 3 beyond this paper checklist.
