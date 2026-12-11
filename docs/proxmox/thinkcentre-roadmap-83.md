# ThinkCentre return roadmap (OPS-26, issue #83)

- Date: 2026-12-11
- Ticket: [#83](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/83)
  (OPS-26). Status: **roadmap only, hardware absent, inventory NOT RUN**.
- Method: offline documentation only. No host was contacted, no inventory
  was run, nothing was installed, initialized, or transferred for this
  document. Every claim below cites a repository document or issue;
  anything not found there is labelled `NOT VERIFIED` or `proposal`.
- Companion documents (this file does not supersede them):
  [thinkcentre-readiness.md](thinkcentre-readiness.md) (2026-12-10,
  recorded-facts inventory table) and
  [thinkcentre-return-roadmap.md](thinkcentre-return-roadmap.md)
  (2026-12-11, return-day procedure). Where those pre-date the executed
  #81 fix, section 2 below corrects the sequencing and says so.

> ## Gates box - nothing here authorizes anything
>
> Each needs a **separate explicit operator approval** before it happens;
> approval for one does not carry to the next (#83 gates):
>
> - OS installation or reinstallation on the ThinkCentre
> - Disk initialization, formatting, wiping, or pool/filesystem creation
> - Any network change (switch port, VLAN/subnet, addressing, resolver
>   or routing configuration)
> - Any data transfer to or from the ThinkCentre (backup write, restore,
>   migration, or sync)

## 1. Inventory: NOT VERIFIED template (hardware absent)

The ThinkCentre is currently **absent** (#83: "The ThinkCentre is
currently absent; this ticket is the roadmap for when it returns. It does
not unblock OPS-05 by itself"; [independent-backup-destination.md](independent-backup-destination.md)
Ticket E matrix row "Other available hardware (ThinkCentre, OPS-05
original)": absent, already owned, capacity unknown). It was also not
present during the Tailscale audit ([tailscale-audit.md](../remote-access/tailscale-audit.md)
section 2, via [thinkcentre-readiness.md](thinkcentre-readiness.md)
section 1).

**Nothing below is measured. Do not fill this table from another
document's figures.** In particular, [hardware-profiles.md](../document-intelligence/hardware-profiles.md)
Profile A (Lenovo ThinkCentre M70q Gen 4, classed `SUPPLIED` from an
operator brief, 2026-12-10) is **not** linked by any source to this
absent second host; [thinkcentre-readiness.md](thinkcentre-readiness.md)
section 1 quarantines that linkage as `NOT VERIFIED`. Profile A figures
must not be used for capacity, power, thermal, or suitability decisions.

Record on return day, **component level only, no serials ever** in any
published artifact (serials/MAC values/UUIDs stay in operator private
notes; #83 scope item 1, [CONTRIBUTING.md](../../CONTRIBUTING.md)
redaction rules):

| Field | Return-day value | Status now |
|---|---|---|
| Model (class/generation) | _to record_ | `NOT VERIFIED` |
| CPU (model, cores/threads) | _to record_ | `NOT VERIFIED` |
| RAM (total, slots populated, type) | _to record_ | `NOT VERIFIED` |
| Disks (count, model class, capacity, interface per disk) | _to record_ | `NOT VERIFIED` |
| NICs (count, link speeds) | _to record_ | `NOT VERIFIED` |
| PSU/adapter (rating, condition) | _to record_ | `NOT VERIFIED` |
| Thermals (idle sample, fan/vent state) | _to record_ | `NOT VERIFIED` |
| OS/firmware currently on unit | _to record, or "none usable"_ | `NOT VERIFIED` |
| Current disk contents | _read-only disposition; treated as unknown_ | `NOT VERIFIED` |
| Network placement (switch, subnet/VLAN, power feed) | _to decide/record_ | `NOT VERIFIED` |

### Exact commands to run when it returns (read-only, then only)

Run only once the hardware is physically back and the operator confirms
it may be powered for inspection. Filter serials out before anything is
saved; never paste raw `dmidecode` output into git
([thinkcentre-return-roadmap.md](thinkcentre-return-roadmap.md)
section 1, same command set):

```bash
# Component level only: model class, CPU, RAM, disk models/capacities, NICs
sudo dmidecode -t system,processor,memory | grep -E 'Manufacturer|Product Name|Version|Type:|Speed:|Size:|Core|Thread'
lscpu
free -h
lsblk -d -o NAME,SIZE,TYPE,MODEL,ROTA
ip -brief link
ip route
# If a usable OS is already present (same redaction rule):
cat /etc/os-release
uptime
sensors   # summarize by class; addresses/serials not recorded
```

Notes: `lsblk` here is identity only - disk *health* is the separate
gated step in section 3. If no usable OS is present, record that fact
instead of installing one (install needs its own approval, Gates box).

## 2. Ranked candidate roles

Scoring criteria (from repo evidence): (i) closes a currently `BLOCKED`
or single-point condition; (ii) interim exists that does not need this
hardware; (iii) what must stop being `NOT VERIFIED` first.

### Rank 1 - (a) Independent backup target for OPS-05: WINNER

Rationale: only role that unblocks a `BLOCKED` ticket. OPS-05 is blocked
solely because no destination independent of the PVE node failure domain
has been named ([backup-recovery-preparation.md](backup-recovery-preparation.md)
section 1; [independent-backup-destination.md](independent-backup-destination.md)
Ticket E: "No verified independent destination exists today; OPS-05
remains BLOCKED"). Ticket E already rows the returning ThinkCentre as
independent-when-it-returns and already owned; its smallest sufficient
step is a tier-1 config-only encrypted restic repository (order 1-10 GB,
retention keep-daily 7 / keep-weekly 4 / keep-monthly 6) which breaks
both recovery cycles in [backup-inventory.md](backup-inventory.md)
(PBS snapshots and NAS VM restore depending on storage from the same
node). The synthetic restic pilot already `PASS`ed offline
([backup-recovery-preparation.md](backup-recovery-preparation.md)
section 4) - mechanics proven, destination missing.

**If only one role is feasible, (a) wins** - subject to the section 3
disk-health/encryption/escrow gates and the section 4 verification.

### Rank 2 - (b) Secondary DNS resolver host (#47 / #81)

Rationale: real gap, correct *target* host, but sequenced after the
interim repair and not dependent on this hardware for that repair.

Evidence and corrected sequencing:

- #81 (OPS-24, closed) probed live: only the primary answered; the
  configured secondary was a dead address with no owner, `pihole2`
  absent ([dns-secondary-resolver-evidence.md](dns-secondary-resolver-evidence.md)
  sections 1-2). **Correction to the 2026-12-10/11 companions:** their
  "start the stopped guest" interim is superseded - #81 executed
  Option A on 2026-12-11 (dead secondary removed from the Docker daemon
  `dns` list; list now `[<dns-primary>]`; Docker restarted cleanly; all
  16 containers returned; resolution verified - section 6 of the same
  evidence doc). There is still no working secondary; the config no
  longer pretends to have one.
- Next DNS steps per #81 section 4 are proposal-only: isolated
  Technitium pilot on the existing stopped guest, primary unchanged;
  assigning the secondary address or moving DHCP/Tailscale split DNS is
  a separate approved unit. None of this needs the ThinkCentre.
- The target architecture ([dns-architecture.md](dns-architecture.md)
  Target item 2) explicitly names "one secondary on a second physical
  host (the ThinkCentre when it returns)" with Technitium native
  clustering (#47, closed as architecture-only). So the ThinkCentre is
  the right target host *after* a working secondary exists and the
  primary is healthy - a migration to target, not a rescue.

### Rank 3 - (c) Monitoring / PBS satellite

Rationale: no cited issue records a gap this role would close. #31
monitoring is decided as Option A (existing host collector emitting a
metrics textfile, [exporter-decision.md](exporter-decision.md)) - no
satellite in that decision. PBS already has a weekly verify job and a
restore drill on the existing container ([pbs-restore-drill.md](pbs-restore-drill.md));
its recorded weakness is same-failure-domain placement, which is role
(a)'s problem. A satellite also depends most on always-on power and
fixed placement (both `NOT VERIFIED`) and adds a second credentialed
reader. Recorded per #83 for completeness; not recommended alone.

### Dissenting conditions (what changes the ranking)

1. **Disk-health or capacity failure on return day eliminates (a)
   first** - a backup target lives or dies on its disks. If (a) fails
   on disks but power/network verify clean, (b) becomes the candidate,
   still only after a working secondary exists (#81 sequence above).
2. **Another verified independent destination demotes (a).** Ticket E's
   zero-cost check (is the existing `<s3-host>` Garage physically
   outside the PVE failure domain, with tier-1 free capacity?) is
   `NOT VERIFIED` today; if it verifies, OPS-05 unblocks without this
   hardware and (b) ranks first among ThinkCentre roles.
3. **No verifiable always-on power, thermals, or stable placement
   eliminates (b) and (c)** regardless of disks: an intermittently
   powered resolver/monitor is not redundancy ("A standby that is off
   is not a standby", [tailscale-audit.md](../remote-access/tailscale-audit.md)
   section 5 via [thinkcentre-readiness.md](thinkcentre-readiness.md)).
   Role (a) tolerates scheduled power only if windows are designed
   around it.
4. **If the #81 pilot fails**, (b) rises in urgency but sequencing
   holds: working secondary first, ThinkCentre target second.

## 3. Per-role prerequisite checklists (nothing here is run)

### Common to every role

- [ ] Hardware physically returned; section 1 inventory recorded at
      component level, serials in operator private notes only.
- [ ] **OS install approval gate:** separate explicit approval recorded
      before any OS install/reinstall (#83). Current OS state
      `NOT VERIFIED` until inspected.
- [ ] **Network placement decided and recorded:** switch port/location,
      subnet/VLAN, static vs DHCP, cabling, power feed. Documented
      intents today ([README.md](README.md) quick path;
      [ssh-network-assessment.md](ssh-network-assessment.md)) do not
      decide this unit's placement - `NOT VERIFIED`. For (a) and (b) it
      must be outside the PVE node failure domain, not a second address
      on it.
- [ ] **Power/thermal verified by measurement:** PSU/adapter identity
      and rating, cable/connector and fan/vent condition, timed idle
      temperature sample from OS sensors if available, operator's
      always-on intention in writing. No assumed mini-PC figures.
- [ ] **Disk health before any data lands, per disk:**
      `smartctl --scan`, `smartctl -H`, `smartctl -A`, short self-test
      (`smartctl -t short`, then `-l selftest`), long self-test
      (`smartctl -t long`, then `-l selftest`), CRC error-count baseline
      recorded ([disk-health-deployment-evidence.md](disk-health-deployment-evidence.md)).
      A disk that cannot report SMART or fails a self-test is excluded;
      "SMART unavailable" is never a pass. Self-tests are a separate
      gated manual step, not part of the collector snapshot.
- [ ] **Formatting forbidden until a verified copy exists elsewhere:**
      current disk contents inventoried read-only first; no wipe/format/
      partition/pool creation until anything the operator needs from
      those disks has a verified copy on a different device, and
      initialization carries its own gate (Gates box).

### Role (a) backup target, additionally

- [ ] Tier-1 scope first: config-only encrypted restic repository
      (PVE + PBS + TrueNAS configs); tier 2 only after tier 1 verifies;
      tier-3 seed is a separate decision ([independent-backup-destination.md](independent-backup-destination.md)).
- [ ] Encryption at rest and in transit from the first byte: encrypted
      restic repo, `sftp:` transport with key forced to the repo
      directory or a local path on the destination's own machine
      ([backup-recovery-preparation.md](backup-recovery-preparation.md)
      section 4). No plaintext tier lands first.
- [ ] **Key escrow before the first production backup:** password in
      operator password manager plus one sealed offline copy, never
      beside the destination (Ticket E blockers; escrow `NOT VERIFIED`).
- [ ] Capacity evidence per disk after the health gate, sized to the
      planned tier with headroom stated.

### Role (b) secondary DNS host, additionally

- [ ] **Sequence gate:** a working secondary exists and the primary is
      healthy first (#81 Option A done 2026-12-11; Technitium pilot per
      #81 section 4 is proposal-only, separate approval). ThinkCentre
      then hosts the #47 target secondary, not a rescue.
- [ ] Address plan replaces the removed dead secondary deliberately
      under its own reviewed change; DHCP/split-DNS move only after
      both resolvers answer UDP **and** TCP probes (#81 discipline).
- [ ] Record ownership per target design: `dnsweaver` owns only
      Docker-derived records, scoped tokens, LAN-only API
      ([dns-architecture.md](dns-architecture.md)).
- [ ] Failover evidence recorded separately for service crash vs host
      loss (host loss is the point of a second physical host).

### Role (c) monitoring/PBS satellite, additionally

- [ ] Named data sources and read-only boundaries written before any
      credential exists: no PBS datastore write, no verify/backup job
      creation without its own gate.
- [ ] Overlap with the existing collector (Option A,
      [exporter-decision.md](exporter-decision.md)) and PBS weekly
      verify job dispositioned explicitly, not duplicated silently.
- [ ] Alert path and self-monitoring defined; always-on power verified
      per common checklist before coverage is claimed.

## 4. Verification before OPS-05 BLOCKED -> VERIFIED

> **OPS-05 stays BLOCKED until its own verification passes. This ticket
> (#83) does not unblock OPS-05, and neither does this document.**
> Hardware returning, inventory recorded, or disks healthy - any subset
> without the full evidence below - leaves OPS-05 `BLOCKED`, reported
> as such ([backup-recovery-preparation.md](backup-recovery-preparation.md)
> section 1; [independent-backup-destination.md](independent-backup-destination.md)).

Gate steps, all required, none executed by this document:

1. **Independence demonstrated:** destination storage not on, behind, or
   dependent on the PVE node, its NAS VM, or their pool; physical
   placement, switch, and power feed recorded.
2. **Disk health evidence** for the exact data disk(s), dated before
   first write: short + long `smartctl` self-tests completed without
   error, `-H`/`-A` recorded, CRC baseline recorded (section 3).
3. **Initialization under its own gate only**, after the
   verified-elsewhere rule (section 3) is satisfied.
4. **Encrypted write + read-back:** tier-1 set written to an encrypted
   restic repository on the ThinkCentre under its own transfer
   approval; checksum manifest (`sha256sum`) of the source set matched
   on read-back.
5. **Repository integrity:** `restic check` passes; `restic check
   --read-data` pass recorded.
6. **Isolated restore:** at least one snapshot restored to a scratch
   location/disposable guest (never over production), outside the
   ThinkCentre, verified usable with matching content hashes;
   wrong-password restore fails (synthetic-pilot requirement).
7. **Retention/scrub cycle:** defined retention (daily 7 / weekly 4 /
   monthly 6) has run at least one scheduled cycle *after* the tested
   restore; scheduled read-data/scrub check recorded (filesystem choice
   `NOT VERIFIED`).
8. **Key escrow confirmed** before first backup: password-manager entry
   plus sealed offline copy (location recorded, value never in repo).
9. **Evidence written up redacted** (component level, role labels, no
   serials/addresses/credentials) so OPS-05 moves on evidence, not
   assertion.

## 5. Cross-links and acceptance mapping

- Parent/architecture: [#47](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/47)
  (HL-40 DNS architecture, closed) -> [dns-architecture.md](dns-architecture.md).
- Secondary-resolver survey: [#81](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/81)
  (OPS-24, closed) -> [dns-secondary-resolver-evidence.md](dns-secondary-resolver-evidence.md)
  (Option A executed 2026-12-11, section 6).
- OPS-05 independent destination: [independent-backup-destination.md](independent-backup-destination.md)
  (Ticket E) and [backup-recovery-preparation.md](backup-recovery-preparation.md)
  section 1; dependency graph in [backup-inventory.md](backup-inventory.md).
- Companions: [thinkcentre-readiness.md](thinkcentre-readiness.md),
  [thinkcentre-return-roadmap.md](thinkcentre-return-roadmap.md).

| #83 acceptance criterion | State with this document |
|---|---|
| Hardware inventory recorded (component level, no serials) | **OPEN pending return.** Section 1 is an explicit `NOT VERIFIED` template plus exact commands-to-run; no values claimed. |
| Ranked role decision with rationale | Section 2: (a) Rank 1/winner, (b) Rank 2, (c) Rank 3, with dissenting conditions. Contingent on return-day evidence. |
| Per-role prerequisite checklist | Section 3 (common + per-role), checklists to execute under the Gates box, not executed checks. |
| OPS-05 stays BLOCKED until its own verification passes | Section 4 restates it as an explicit gate; this ticket does not unblock OPS-05. |

## 6. NOT RUN / NOT VERIFIED

NOT RUN by this document: hardware inventory (section 1 commands are
for return day), any `smartctl` self-test, OS install, disk
initialization, network change, service install, backup, transfer, or
restore; any host contact of any kind.

`NOT VERIFIED` (open until hardware returns or a gated step runs):
model/CPU/RAM/disks/capacity/health/NICs of the returning unit; link to
hardware-profile Profile A; PSU rating, thermals, always-on behaviour;
current OS/firmware and disk contents; network placement and role-(a)
filesystem; key escrow; every section 3 prerequisite beyond this paper
checklist; every section 4 pass criterion. Anything in this document
not cited to a repo source is a `proposal`, not a fact.
