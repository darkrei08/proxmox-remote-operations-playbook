# ThinkCentre return roadmap (OPS-26, issue #83)

- Date: 2026-12-11
- Ticket: [#83](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/83)
  (OPS-26). Status: **roadmap only, hardware absent**.
- Method: offline documentation only. No host was contacted, no inventory
  was run, nothing was installed and no data was transferred for this
  document. Every claim below cites a repository document or issue;
  anything else is `NOT VERIFIED`.
- Companion document: [thinkcentre-readiness.md](thinkcentre-readiness.md)
  (2026-12-10) already records the same absent-hardware status and the
  same ranking. This roadmap is the return-day procedure and the OPS-05
  verification gate; it does not supersede or contradict that file.

> ## Gates box - nothing here authorizes anything
>
> Each of the following needs a **separate explicit operator approval**
> before it happens; approval for one does not carry to the next:
>
> - OS installation or reinstallation on the ThinkCentre
> - Disk initialization, formatting, wiping, or pool/filesystem creation
> - Any network change (switch port, VLAN/subnet assignment, addressing,
>   resolver or routing configuration)
> - Any data transfer to or from the ThinkCentre (backup write, restore,
>   migration, or sync)
>
> This document authorizes none of them. It only defines what must be
> measured, decided, and proven, in that order, after the hardware returns.

## 1. Status on 2026-12-11: hardware absent, inventory NOT RUN

The ThinkCentre is currently **absent** (#83: "The ThinkCentre is
currently absent; this ticket is the roadmap for when it returns. It does
not unblock OPS-05 by itself"; [independent-backup-destination.md](independent-backup-destination.md),
Ticket E matrix: "hardware absent; roadmap only"). It was also not
present during the Tailscale audit ([tailscale-audit.md](../remote-access/tailscale-audit.md)
section 2).

Inventory status: **NOT RUN**. No component value in this document is
measured. Model, CPU, RAM, disks, NICs, power supply, thermals, current
OS/firmware state, and network placement are all `NOT VERIFIED` for the
returning unit (see [thinkcentre-readiness.md](thinkcentre-readiness.md)
section 1 for the recorded-facts table).

One transfer error to avoid: [hardware-profiles.md](../document-intelligence/hardware-profiles.md)
Profile A describes a Lenovo ThinkCentre M70q Gen 4 workstation classed
`SUPPLIED` (operator brief, 2026-12-10), not measured. No source links
Profile A to the absent second host, and
[thinkcentre-readiness.md](thinkcentre-readiness.md) quarantines that
linkage as `NOT VERIFIED`. Do not use Profile A figures for capacity,
power, thermal, or suitability decisions for this roadmap.

### Return-day inventory: exact read-only commands (to run only then)

Run these only once the hardware is physically back, read-only, and
only after the operator confirms the unit may be powered for inspection.
Record **component level only** (model class, CPU model/cores, RAM
size/slots/populated, disk count/models/capacities/interfaces, NIC
count/speeds). Serial numbers, MAC values beyond a count, UUIDs, and
any credential stay in the operator's private notes and never enter a
published artifact.

```bash
# System/product and CPU/RAM at component level (filter serials out
# before anything is saved; do not paste raw dmidecode output into git)
sudo dmidecode -t system,processor,memory | grep -E 'Manufacturer|Product Name|Version|Type:|Speed:|Size:|Core|Thread'
lscpu
free -h
lsblk -d -o NAME,SIZE,TYPE,MODEL,ROTA
ip -brief link
ip route
```

Notes for whoever runs this on return day:

- `dmidecode` prints serials by default: pipe through a filter as above
  (or transcribe component fields by hand) and keep the raw output
  outside the repository.
- `lsblk` here is size/type/model only; device health is a separate
  gated step (section 3), not part of the inventory pass.
- `ip` output is summarized as link count/speed/class only; addresses
  are not recorded in published artifacts, per
  [CONTRIBUTING.md](../../CONTRIBUTING.md) redaction rules and the
  placeholder convention used in [guest-inventory.md](guest-inventory.md).
- Companion reads if the OS already on the unit is usable, same rule:
  `cat /etc/os-release`, `uptime`, `sensors` output summarized by class.
  If no usable OS is present, record that fact instead of installing one.

## 2. Ranked candidate roles, scored against actual gaps

Scoring criteria, from the evidence in this repository: (i) does the
role close a currently `BLOCKED` or single-point condition; (ii) does it
need the returning hardware at all, or is there a cheaper interim that
does not; (iii) what must stop being `NOT VERIFIED` before it is safe.

### Rank 1 - (a) Independent backup target for OPS-05: WINNER

One-line rationale: it is the only role that unblocks a `BLOCKED`
ticket, because OPS-05 is blocked solely for lack of a destination
independent of the PVE node failure domain.

Grounding:

- OPS-05 is `BLOCKED`: "no independent destination has been decided or
  approved yet", and staging only on the PVE host "would recreate the
  single-node failure" recorded in [backup-inventory.md](backup-inventory.md)
  ([backup-recovery-preparation.md](backup-recovery-preparation.md)
  section 1).
- Issue #26 (H06) requires backups/restores independent of the systems
  they protect and an off-host copy decision; that decision is still
  open ([optimization-reconciliation.md](optimization-reconciliation.md):
  "off-host copy decision still unmet - no independent destination
  exists (OPS-05 BLOCKED)").
- Issue #46 / [backup-inventory.md](backup-inventory.md) records the
  circular recovery graph: PBS snapshots and the NAS VM restore depend
  on storage served by the same node they protect (cycles named in
  section 2 of that inventory; restore tests there `NOT RUN`).
- Ticket E ([independent-backup-destination.md](independent-backup-destination.md))
  already rows the returning ThinkCentre as "Yes, when it returns",
  "Yes (already owned)", capacity unknown until inventory, blocked only
  until return plus #83 verification. Its smallest sufficient step is a
  tier-1 config-only encrypted restic repository (order 1-10 GB with
  the PBS-aligned retention in
  [backup-recovery-preparation.md](backup-recovery-preparation.md)
  section 4: keep-daily 7, keep-weekly 4, keep-monthly 6), which "breaks
  both recovery cycles" without needing the tier-3 seed.
- The synthetic restic pilot already `PASS`ed offline
  ([backup-recovery-preparation.md](backup-recovery-preparation.md)
  section 4), so the mechanics are proven; only the destination is
  missing.

**If only one role is feasible, (a) wins**, subject to the disk-health,
encryption, and key-escrow gates in sections 3-4 passing.

### Rank 2 - (b) Secondary DNS resolver host

One-line rationale: a real, evidence-backed gap, but the interim repair
does not need this hardware, and the target role is sequenced after it.

Grounding:

- OPS-24 / issue #81 and [guest-inventory.md](guest-inventory.md)
  (2026-12-10): only the primary resolver answers UDP/TCP port 53; the
  configured secondary does not answer, the secondary-role guest is
  stopped (inside state `NOT VERIFIED`), no sync process is running,
  and the Docker daemon still lists the dead secondary. The smallest
  reversible repair there is starting that stopped guest under its own
  gate - no hardware return and no OS install required, but it stays
  inside the PVE node failure domain.
- The target architecture ([dns-architecture.md](dns-architecture.md)
  section 2) explicitly names "one secondary on a second physical host
  (the ThinkCentre when it returns)" with Technitium native clustering
  (#47, since closed as architecture-only). So the ThinkCentre is the
  right *target* host, but only after #81 restores a working secondary
  and the primary is healthy; there is no #47-before-#81 step.

### Rank 3 - (c) Monitoring / PBS satellite

One-line rationale: weakest evidence of need; nothing in the cited
issues records a gap that a satellite on this hardware would close.

Grounding:

- Issue #31 (H11, monitoring/exporters) is addressed, as a decision, by
  Option A in [exporter-decision.md](exporter-decision.md): the existing
  host collector optionally emits a metrics textfile, with no new daemon
  and no satellite role. A ThinkCentre satellite is not in that decision.
- Issue #46 / [pbs-restore-drill.md](pbs-restore-drill.md): a weekly PBS
  verify job was created under Gate 2A and a restore drill exists on the
  existing PBS container; the recorded weakness is that all of it sits
  in the same failure domain, which is role (a)'s problem, not a
  monitoring-host problem.
- A satellite also adds a second credentialed reader of host/backup
  state and depends most on always-on power and fixed network placement
  - both `NOT VERIFIED` (section 3). Recorded for completeness per #83;
  not recommended as the single feasible role.

### What changes the ranking

- Disk-health or capacity failure on return day eliminates (a) first:
  a backup target lives or dies on its disks. If (a) is eliminated by
  disks but power/network verify cleanly, (b) becomes the candidate -
  only after the #81 interim secondary is working, so the ThinkCentre
  hosts the #47 target rather than a rescue.
- Another verified independent destination (for example the Ticket E
  zero-cost verification of the existing S3/Garage host placement and
  free capacity) would satisfy OPS-05 without this hardware and demote
  (a); (b) would then rank first among ThinkCentre roles.
- If always-on power, thermals, or a stable network placement cannot be
  verified, (b) and (c) are eliminated regardless of disk state: an
  intermittently powered resolver or monitor is not redundancy
  ([tailscale-audit.md](../remote-access/tailscale-audit.md) section 5:
  "A standby that is off is not a standby"). Role (a) tolerates
  scheduled power better, but only if the backup/restore windows are
  explicitly designed around it.
- If the #81 interim repair fails or the stopped secondary proves
  unusable, (b) rises in urgency but the sequencing still holds:
  working secondary first, ThinkCentre target second.

## 3. Per-role prerequisite checklists (checklists only, nothing run)

### Common to every role

- [ ] Hardware physically returned; section 1 inventory recorded at
      component level, serials kept in operator private notes only.
- [ ] OS install approval: separate explicit approval recorded before
      any OS is installed or reinstalled (#83 gates). Current OS/OS
      state on the unit is `NOT VERIFIED` until inspected.
- [ ] Power/thermal verified by measurement before any 24x7 role
      (checklist only): PSU/adapter identity and rating recorded;
      cable and connector condition inspected; vents/fan inspected for
      obstruction and dust; timed idle temperature sample recorded from
      OS sensors if available; operator's always-on intention written
      down (the open question in
      [tailscale-audit.md](../remote-access/tailscale-audit.md) section 5).
      No assumed mini-PC power or thermal figures - none are in evidence
      for this unit.
- [ ] Network placement decided and recorded. Documented intents today:
      test guests stay on the `vmbr0` class bridge isolated from
      production ([README.md](README.md) quick path); the PVE node has
      two bridge-class interfaces (`vmbr0` class and its VLAN-tagged
      child class) over a single 2.5 Gb/s NIC
      ([ssh-network-assessment.md](ssh-network-assessment.md)).
      `NOT VERIFIED` / undecided for the ThinkCentre: switch port and
      physical location, which subnet/VLAN (if any) it joins, static
      vs DHCP addressing, cabling, and which power feed it shares.
      For roles (a) and (b) the placement must actually be outside the
      PVE node failure domain, not merely a second address on it.
- [ ] Disk health checked **before any data lands**, per disk:
  `smartctl --scan` to enumerate, `smartctl -H` and `smartctl -A` for
  health/attributes, a short self-test (`smartctl -t short`, then
  `smartctl -l selftest`), then a long self-test
  (`smartctl -t long`, then `smartctl -l selftest`). Record a CRC
  error-count baseline (the `UDMA_CRC` attribute class, per
  [disk-health-deployment-evidence.md](disk-health-deployment-evidence.md))
  before first write so later growth is detectable. Gated details:
  self-tests are a separate manual step, not part of the read-only
  collector snapshot ([thinkcentre-readiness.md](thinkcentre-readiness.md)
  section 3); a disk that cannot report SMART, fails a self-test, or
  shows reallocated/pending growth is excluded - "SMART unavailable"
  is never a pass.
- [ ] **Formatting forbidden until a backup is verified elsewhere:**
  unknown current disk contents are inventoried read-only first; no
  wipe, format, partition, or pool creation happens until any data the
  operator needs from those disks has a verified copy on a different
  device, and initialization itself carries its own gate (Gates box).
- [ ] Backup/restore isolation implications recorded for the chosen
      role: which failure domains it removes (host, pool, power,
      network path) and which it still shares. A target reachable only
      through the PVE node, its NAS VM, or its pool does not satisfy
      OPS-05 ([backup-inventory.md](backup-inventory.md) recovery graph).

### Role (a) backup target, additionally

- [ ] Tier-1 scope first: config-only encrypted restic repository
      (PVE + PBS + TrueNAS configs) per Ticket E tiers; tier 2 follows
      only after tier 1 verifies; the tier-3 full-datastore seed is a
      separate decision, not implied ([independent-backup-destination.md](independent-backup-destination.md)).
- [ ] Encryption at rest and in transit from the first byte: restic
      repository encrypted, transport `sftp:` with a key forced to the
      repository directory or a local path on the destination's own
      machine ([backup-recovery-preparation.md](backup-recovery-preparation.md)
      section 4). No plaintext tier lands first.
- [ ] Key escrow in place **before** the first production backup:
      repository password in the operator password manager plus one
      sealed offline copy, never beside the destination (Ticket E
      blockers; escrow currently `NOT VERIFIED`).
- [ ] Capacity evidence per disk after the health gate, sized against
      the tier actually planned, headroom stated.

### Role (b) secondary DNS host, additionally

- [ ] #81 interim state reached first: a working secondary exists and
      the primary is healthy; the ThinkCentre then hosts the #47 target
      Technitium secondary with native clustering, not a rescue
      ([dns-architecture.md](dns-architecture.md), [guest-inventory.md](guest-inventory.md)
      smallest-repair design).
- [ ] Address plan replaces the dead configured secondary deliberately
      under its own reviewed change; DHCP and split-DNS move only after
      both resolvers answer UDP and TCP probes (the per-transport probe
      discipline of #81).
- [ ] Record ownership follows the target design: `dnsweaver` owns only
      Docker-derived records, scoped tokens, LAN-only API
      ([dns-architecture.md](dns-architecture.md)).
- [ ] Failover evidence planned and recorded separately for service
      crash vs host loss; the latter is the whole point of a second
      physical host.

### Role (c) monitoring/PBS satellite, additionally

- [ ] Named data sources and read-only boundaries written before any
      credential exists: which hosts/APIs it may read, no PBS datastore
      write access, no verify/backup job creation without its own gate.
- [ ] Overlap with the existing host collector (Option A,
      [exporter-decision.md](exporter-decision.md)) and the PBS weekly
      verify job ([pbs-restore-drill.md](pbs-restore-drill.md))
      dispositioned explicitly, not duplicated silently.
- [ ] Alert path and self-monitoring defined (a monitor that cannot
      report its own death is not evidence); always-on power verified
      per the common checklist before coverage is claimed.

## 4. OPS-05 verification definition: BLOCKED to VERIFIED (checklist, NOT executed)

OPS-05 / issue #26 Gate B (restore independence) stays **BLOCKED** until
*every* item below is evidenced for the ThinkCentre (or another named
target). This roadmap alone changes nothing; partial completion (for
example hardware returned and disks healthy, but no read-back) leaves
OPS-05 BLOCKED and is reported as such. None of this has been executed.

- [ ] Independent failure domain demonstrated: destination storage is
      not on, behind, or dependent on the PVE node, its NAS VM, or
      their pool; physical placement, switch, and power feed recorded
      ([ssh-network-assessment.md](ssh-network-assessment.md) is the
      baseline for what "shared" means today: one node, one NIC class).
- [ ] Disk health evidence for the exact data disk(s), dated before
      first write: `smartctl -t short` and `-t long` completed without
      error, `-H`/`-A` recorded, CRC baseline recorded (section 3).
- [ ] Initialization under its own gate only, after the
      verified-elsewhere rule in section 3 is satisfied.
- [ ] Encrypted write + checksum-verified transfer: a tier-1 set
      written to an encrypted restic repository on the ThinkCentre,
      transfer completed under its own approval, `sha256sum` manifest
      of the source set matched on read-back.
- [ ] Repository integrity: `restic check` passes, and a
      `restic check --read-data` pass is recorded ([backup-recovery-preparation.md](backup-recovery-preparation.md)
      section 4 retention/check discipline).
- [ ] Isolated restore target run: at least one snapshot restored to a
      scratch location / disposable guest (never over production, per
      #26 approval gates), restored outside the ThinkCentre, and
      verified usable with matching content hashes; wrong-password
      restore fails as the synthetic pilot requires.
- [ ] Retention/scrub evidence: the defined retention
      (keep-daily 7 / keep-weekly 4 / keep-monthly 6) has run at least
      one scheduled cycle **after** the tested restore (retention
      enforcement gate R2 follows restore-test gate R3 in
      [backup-recovery-preparation.md](backup-recovery-preparation.md)
      section 5), and a scheduled data-read/scrub-class check
      (`restic check --read-data`, plus filesystem scrub if the chosen
      filesystem provides one - filesystem choice `NOT VERIFIED`) is
      recorded with its result.
- [ ] Key escrow confirmed in place before first backup: password
      manager entry plus sealed offline copy (location recorded, value
      never in the repository).
- [ ] Evidence written up redacted (component level, role labels, no
      serials/addresses/credentials) so OPS-05 can move BLOCKED to
      VERIFIED on evidence, not on assertion.

## 5. Acceptance mapping for #83 (OPS-26)

| #83 acceptance criterion | State with this document |
|---|---|
| Hardware inventory recorded (component level, no serials) | **OPEN pending hardware return.** Section 1 defines the exact read-only commands and the component-level rule; the inventory itself stays open until the unit returns and they are run. |
| Ranked role decision with rationale | Defined here (section 2): (a) backup target rank 1 and winner if only one role is feasible, (b) secondary DNS rank 2, (c) monitoring/PBS satellite rank 3, with the conditions that change the ranking. Decision remains contingent on return-day disk/power/network evidence. |
| Per-role prerequisite checklist | Defined here (section 3) as checklists to execute under the Gates box, not as executed checks. |
| OPS-05 stays BLOCKED until its own verification passes | Restated and operationalized in section 4; nothing here unblocks OPS-05. |

What reopens or completes this ticket:

- **Completes:** hardware returns, section 1 inventory is recorded at
  component level, and the section 2 winner is confirmed or revised
  against that evidence (with per-role prerequisites and the section 4
  gate referenced from the closing update). Note that completing #83
  does **not** by itself verify OPS-05.
- **Reopens / revises:** the winner fails its prerequisites on return
  day (disk health, capacity, power/thermal, placement), a different
  independent destination is verified first (Ticket E route), or the
  #81/#47 DNS sequence changes the target host assumption. The ranking
  is then re-scored under section 2's "what changes the ranking" rules
  rather than silently carried over.

Consistent with [optimization-reconciliation.md](optimization-reconciliation.md):
#83 (OPS-26) open and `BLOCKED`, ThinkCentre absent, roadmap only;
OPS-05 stays BLOCKED until its own verification passes.

## 6. NOT RUN / NOT VERIFIED

NOT RUN by this document (offline docs only):

- Hardware inventory of any kind (the section 1 commands) - the
  hardware is absent; every command listed is for return day.
- Any `smartctl` self-test, disk initialization, OS installation,
  network change, service installation, backup, transfer, or restore.
- Any host contact of any kind.

NOT VERIFIED (open until the hardware returns or a gated step runs):

- Model, CPU, RAM, disks/capacity/health, NICs of the returning unit;
  link between the absent host and hardware-profile Profile A.
- Power/PSU rating, thermals, fan state, always-on behaviour.
- OS/firmware currently on the unit and current disk contents.
- Network placement (switch, subnet/VLAN, addressing, power feed) and
  the filesystem to be used for role (a).
- Key escrow in place; every per-role prerequisite in section 3 beyond
  this paper checklist; every OPS-05 pass criterion in section 4.
