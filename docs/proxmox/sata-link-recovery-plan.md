# SATA link recovery plan: `ata3` / suspect bay downshift

Status: planning only. It records read-only measurements and the physical
isolation sequence. Nothing here authorizes unplugging a disk on a running host.

> **HARD GATE:** the physical steps require a planned power-down of the storage
> VM, a verified export of its pool, a readable backup that does not depend on
> the inactive PBS storage, and the operator physically present at the chassis.
> No disk is pulled while a pool is imported. Every phase below is `NOT RUN`.

Private values (host address, disk serials, VM IDs, guest names, storage and
volume-group names) are replaced with placeholders, following
[retention-plan.md](retention-plan.md). The real mapping stays in the operator's
private notes.

## Provenance

| Item | Value |
|---|---|
| Local issue | [#25](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/25) H05 (LVM-thin and NVMe I/O health and tuning) |
| Source issue | none |
| Measurement dates | `2026-12-07` and `2026-12-08`, read-only SSH; not re-executed for this document |
| Document retrieval date | `2026-12-08` |
| Redaction | Placeholders only. No private hostname, private IPv4 address, credential, guest ID, disk serial, storage or volume-group name, or operator-specific path is copied |

## Status vocabulary

| Status | Meaning |
|---|---|
| `PASS` | A recorded read-only observation or source inspection supports the claim |
| `BLOCKED` | The action is gated by a verified backup, a pool export, or a separate approval |
| `NOT RUN` | The command or change was not executed in this work unit |
| `NOT VERIFIED` | Source evidence is absent, incomplete, or conflicting |

## Symptom as measured

All values below are read-only observations; they are the baseline this plan
argues from.

| Observation | Value | Command |
|---|---|---|
| Link speed, four ports | `6.0 / 6.0 / 1.5 / 6.0 Gbps` (`link1..link4`) | `cat /sys/class/ata_link/link{1..4}/sata_spd` |
| LPM policy, suspect controller | `max_performance` (applied `2026-12-07 ~16:41`) | `cat /sys/class/scsi_host/host*/link_power_management_policy` |
| `ata3.00: exception` since the mitigation | `72`, all inside `11:01:51`-`11:15:41` | `journalctl -k -b --since '2026-12-07 16:41' \| grep -c 'ata3.00: exception'` |
| `hard resetting link` for `ata3` | `72` in the same window | `dmesg -T \| grep ata3 \| grep -c 'hard resetting link'` |
| `UDMA_CRC_Error_Count`, suspect disk | `7411` -> `7485` (`+74`) | `smartctl -A /dev/disk/by-id/ata-<MODEL>_<SUSPECT_SERIAL> \| awk '/UDMA_CRC/{print $10}'` |
| Media counters, same disk | `5=0`, `187=0`, `197=0`, `198=0`, `194=37 C` | `smartctl -A /dev/disk/by-id/ata-<MODEL>_<SUSPECT_SERIAL>` |
| Whole-boot `ata3` exceptions before the change | `2849`, last at `Dec 06 09:13:20` | `journalctl -k -b \| grep 'ata3.00: exception'` |

Two conclusions follow directly:

1. `max_performance` removed one trigger but did not stop the failures: 18.3
   clean hours, then a 14-minute burst with 72 hard resets. LPM is necessary,
   not sufficient.
2. Media is clean and only transport fails. The fault is in the path: connector,
   cable, backplane bay, or the drive's own interface.

## Facts established about this host (read-only)

| Fact | Value |
|---|---|
| Disks | four `ST14000NM001G-2KJ103` (Seagate Exos X16, 14 TB) |
| Suspect disk consumer | block-passthrough to VM `<VM_STORAGE_ID>` as `scsi1`, by-id, serial `<SUSPECT_SERIAL>` |
| Other disks | the other three of `scsi1`-`scsi4`, same VM |
| Host-local use of the four SATA disks | none: no local zpool, the only PV is the NVMe `<PVE_VG>` volume group |
| Controller layout | `05:00.0` owns `ata1`/`ata2`, `05:00.1` owns `ata3`/`ata4`; the suspect link is port 1 of `05:00.1` |
| Mapping basis | `/dev/disk/by-path/pci-0000:05:00.1-ata-1` resolves to the suspect disk and `/sys/block/<DEV>/device` resolves to `.../ata3/host2/...`, so port, host and slot are measured; the physical **bay number** is not |
| Enclosure services | absent: `/sys/class/enclosure` does not exist and there is no `/dev/ses*`; `lsscsi` and `sg_ses` are installed but have no enclosure device to query |
| Guest auto-start | `onboot: 1`, and `boot: order=sata0;ide2;net0` excludes the four data slots |
| Passthrough style | individual `/dev/disk/by-id` devices, **no** `hostpci` entries |

The last row rules out a controller-passthrough workaround (a replacement AHCI
shim such as the DKMS module documented for this chassis) as a prerequisite: the
disks reach the guest as devices, not as controllers. The `onboot: 1` row is a
real hazard in this procedure, because an unattended start after the swap would
import a pool with one member in a different bay.

## Decision model

One power-down answers the question. The swap isolates the fault domain.

| Outcome after the mutual swap | Conclusion | Next action |
|---|---|---|
| `<SUSPECT_SERIAL>` holds `6.0 Gbps` and its CRC delta is `0` across the Phase 5 workload, and the old bay holds `6.0 Gbps` with `<KNOWN_GOOD_SERIAL>` | drive interface is fine; the suspect bay or its cable is the fault | bay/cable remediation as its own work unit: reseat first, then cable or bay replacement, constrained by parts availability (see Sources) |
| `<SUSPECT_SERIAL>` again falls to `1.5 Gbps` and its CRC rises in the new bay | fault travels with the drive | RMA attempt expecting a likely no-trouble-found refusal: Seagate does not treat SMART attribute counters as a defect (see Sources) |
| Both bays degrade with their own original disks | backplane or controller-level problem | stop swapping disks; open an AOOSTAR support case with the evidence bundle from Phase 6 |
| Neither degrades | intermittent and load-triggered, not reproduced by one swap | do not replace hardware; extend observation to 7 days under the load that preceded the burst, then re-decide |

Do not skip to "replace the drive". On this chassis model the published case of
the same symptom moved the drive between bays without reproducing the error and
still ended with a drive replacement, which then certified at zero (see Sources).
The swap is what makes that replacement defensible, and it is what separates a
bay fault from a drive fault.

## Bay mapping without a power-down

Short answer: **software cannot name the bay on this chassis.** Four SATA disks on
plain AHCI expose no enclosure processor, so the map is proved either by a bay
activity LED while the host is up, or by tracing the cable with the host powered
off. Plan for the LED test, accept the trace as fallback.

### Probes that cannot answer the question here

Run them once and record the result, so the next session does not repeat the work.

| Probe | Command | Expected on this host | Why it fails here |
|---|---|---|---|
| Enclosure class | `ls -l /sys/class/enclosure/` | `No such file or directory` | the class exists only when the enclosure driver binds hardware with an enclosure processor |
| SES device | `lsscsi -g \| grep -i enclosu` | no line | SES is its own SCSI device; none exists on this controller |
| Per-disk SES | `sg_ses /dev/disk/by-id/ata-<MODEL>_<SUSPECT_SERIAL>; echo $?` | non-zero exit | needs an SES device; ATA IDENTIFY carries no slot topology |
| ATA IDENTIFY | `smartctl -i` / `hdparm -I` | model, serial, link speed | identity only, no backplane information |
| Path | `readlink -f /dev/disk/by-path/*ata*` | `pci-0000:05:00.1-ata-1` | encodes the **port**, not the bay |

So `ata3` is port 1 of controller function `05:00.1`, and nothing above turns it
into a bay number. Linux `sdX` names follow the SATA ports, and no published
port-to-bay map exists for this chassis.

### The method that may work without a power-down: the bay activity LED

Working assumption, not a sourced fact: on this chassis a tray's activity LED is
driven by the drive's activity signal, so reading a disk makes the LED of the bay
holding it flash. No source documents that behaviour for this backplane, and the
SGPIO addressable-LED mechanism in the `ledctl` source is a different route that
has not been shown to work here. Observe the LED once for one known disk before
trusting the loop below; until then the cable trace is the primary route.

Precondition: the pool is exported and the storage VM is stopped (Phase 2 steps
1-4), so this loop is the only reader of the devices.

```sh
out=/root/bay-map-$(date +%F).txt
for d in /dev/sd?; do
  printf '%s %s ' "$d" "$(smartctl -i "$d" | awk '/Serial Number/{print $3}')"
  dd if="$d" of=/dev/null bs=1M count=2048 iflag=direct status=none &
  ddpid=$!
  read -r -p 'which bay is blinking? ' bay
  kill "$ddpid" 2>/dev/null; wait "$ddpid" 2>/dev/null
  echo "$bay" | tee -a "$out"
done
sort -o "$out" "$out"
```

Expected: one bay flashes per read, the operator types its number, and the file
ends with four lines `sdX <SERIAL> <BAY>`. 2048 MiB takes about 11 s at 1.5 Gbps
and about 3 s at 6.0 Gbps. The reads are read-only and change no disk counter.

### Fallback: physical trace during the power-down

If the bays have no activity LED, or the LED does not follow the read, the map is
provable only with the chassis open: trace each bay connector to its mainboard
port. Photograph the bays and label each cable before unplugging anything. No
amount of `smartctl`, `sg_ses` or `hdparm` output substitutes for that.

## SATA LPM state measured on 2026-12-09

- Before the change only the port carrying the suspect disk read
  `max_performance`; the other three read `med_power_with_dipm`, and the kernel
  parameter `ahci.mobile_lpm_policy` was at its default `-1`.
- All four ports now read `max_performance`. The previous setting was runtime-only
  and would have been lost on the next reboot, so it is persisted by
  `sata-lpm-max.service` (oneshot, enabled): the kernel option
  `ahci.mobile_lpm_policy=1` is ignored on ports that advertise hot-plug or eSATA
  (early return in `ahci_update_initial_lpm_policy`), while a runtime write to
  `link_power_management_policy` is accepted. This unit was added outside the
  scope of this plan.
- The suspect disk still negotiated 1.5 Gb/s and its `UDMA_CRC_Error_Count` moved
  from 7485 to 7570, so LPM was not the remaining cause.
- Bay order on the WTR PRO: bay 1 is the bottom bay and bay 4 the top; `sdX`
  letters follow the SATA ports, not the bays, so every step stays keyed by
  serial.

## Procedure

### Phase 0: prepare (before touching hardware)

1. Open a work unit with this document as the plan and the acceptance criteria
   below. Record the maintenance window.
2. Confirm a readable backup of the guest pool exists through a route that does
   not depend on the inactive `<PBS_STORAGE_ID>` storage. If no such backup
   exists, the physical step does not start: an unreachable PBS is not a backup,
   and re-pointing that storage is a separate work unit (see Out of scope).
3. Record the current mapping and the pool topology, so a later degraded state
   cannot be misread as a successful swap:

   ```bash
   lsblk -o NAME,SIZE,SERIAL,MODEL
   ls /dev/disk/by-path | grep ata
   grep -E '^(scsi[0-9]+|boot|onboot|startup):' \
     /etc/pve/qemu-server/<VM_STORAGE_ID>.conf
   zpool status; zpool list -v            # inside the guest
   ```

4. Photograph the chassis bays before opening it and label each cable. The bay
   number itself is proved in Phase 2 step 5, not here: `ata3` is a Linux link
   name and identifies no bay.

### Phase 1: pre-powerdown evidence

```bash
team=pre; out=/root/sata-$team-$(date +%F)
mkdir -p "$out"
cat /sys/class/ata_link/link*/sata_spd > "$out/links.txt"
cat /sys/class/scsi_host/host*/link_power_management_policy > "$out/lpm.txt"
journalctl -k -b --since '-7 days' > "$out/kernel.log"
for d in /dev/sd?; do smartctl -A "$d" > "$out/smart-$(basename $d).txt"; done
```

Keep these files: `199` is a lifetime counter, so only the deltas between `pre`
and `post` mean anything.

### Phase 2: export the pool, map the bays, then shut the guest down

Order matters: export **inside** the guest first, prove the bay map while the
host is still up, then power the guest off. A `qm shutdown` alone unmounts
datasets and powers the guest off cleanly, but it does not mark the devices as
exported and does not detach the pool from the guest configuration.

```bash
# 1. inside the guest: no running jobs
midclt call core.get_jobs | jq -r '.[] | select(.state=="RUNNING") | .method'
# expected: no output

# 2. inside the guest: export without destroying anything
zpool list
midclt call pool.export <POOL_ID> '{"cascade": true, "destroy": false}'
zpool list; zpool status
# expected after export: "no pools available" from both commands

# 3. on the host: clean shutdown, then wait
qm shutdown <VM_STORAGE_ID> --timeout 300 && qm wait <VM_STORAGE_ID>
qm status <VM_STORAGE_ID>
# expected: status: stopped

# 4. on the host: nothing may still hold the disks
pgrep -af 'kvm -id <VM_STORAGE_ID>'
fuser -v /dev/disk/by-id/ata-<MODEL>_<SUSPECT_SERIAL>
lsof /dev/disk/by-id/ata-<MODEL>_<SUSPECT_SERIAL> 2>/dev/null
# expected: no output from all three
```

Why the export and not just the shutdown:

- `pool.export` unmounts every dataset and marks the devices exported, so the
  drives become portable and an import cannot fail with "in use by another
  machine".
- An exported pool is no longer attached to the guest configuration, so the next
  boot does not re-attach it. That matters here: with one disk in a different bay,
  an automatic re-attach is exactly the mechanism that would fault a vdev before
  anyone looks at the link speed. With `onboot: 1` the guest would try on its own.
- The UI equivalent is Storage > Export/Disconnect with **Destroy data on this
  pool** not selected. Stop the services the dialog lists (SMB, NFS, iSCSI)
  rather than letting the export fail on a busy pool.
- `destroy: false` is the difference between a planned swap and total data loss.

`qm stop` is not a shortcut: PVE documents it as "akin to pulling the power plug
of a running computer and may damage the VM data". Use it only if `shutdown`
hangs, and record why first.

The export cannot be confirmed from the host: the host cannot read the guest's
pool state and `pvesm` does not track it. The export is proved inside the guest
(step 2); the host proves only that the VM is stopped and that no process still
holds the devices (step 4). Those are two different claims.

5. With the host still up and the pool exported, prove the bay map with the LED
   loop above and record the result outside Git. This is the last moment the map
   can be proved without a screwdriver; if the bays have no activity LED, the map
   is proved by cable trace in Phase 3.

Then `poweroff` the host and wait for the power LED, not for the SSH session to
close.

### Phase 2.5: configuration invariants of the swap

Record the guest configuration before the power-down and diff it after the
reboot. The swap must not change a single line of it.

```bash
qm config <VM_STORAGE_ID> | grep -E '^(scsi[0-9]+|boot|onboot|startup):'
```

Expected, one line per disk, with no `/dev/sd` and no `by-path` anywhere:

```
scsiN: /dev/disk/by-id/ata-<MODEL>_<SUSPECT_SERIAL>,size=<SIZE>K
```

| Invariant | Why | Check |
|---|---|---|
| Path is `ata-<MODEL>_<SERIAL>` | `by-id` is derived from the ATA IDENTIFY serial, so the same disk yields the same path on any port: this is what makes the swap transparent | `ls -l /dev/disk/by-id/ \| grep <SUSPECT_SERIAL>` |
| No `by-path`, no `/dev/sdX` | `by-path` encodes the PCI/port topology, so it follows the bay and breaks on the swap | grep of `qm config` |
| Slot `scsiN` keeps its serial | the slot is the guest's device address; binding it to the serial keeps the guest disk order unchanged | diff of `qm config` |
| `size=` | purely informational, so a mismatch on a replacement disk is cosmetic | compare with `blockdev --getsize64` |
| `serial=` | only if set deliberately; a stale value mislabels the disk in the guest after a swap or RMA | absent, or matching the disk |
| `boot: order=` | measured value already excludes the four data slots | `qm config \| grep '^boot'` |
| `onboot`, `startup` | an automatic start while a disk sits in another bay imports a pool missing a vdev; measured `onboot: 1` | `qm config \| grep -E 'onboot\|startup'` |

Nothing needs to be re-attached or rescanned after the swap: PVE resolves the
`by-id` path at VM start and the host reboots as part of the procedure. If an
invariant is broken, the guest starts with a disk in a different slot or fails to
start because the recorded path no longer resolves. That is a configuration bug,
not a hardware result.

### Phase 3: physical

1. Identify the suspect bay from the map proved in Phase 2 step 5 or by cable
   trace, never from the `ata3` name.
2. Unseat the drive; note connector condition, cable routing, and whether the
   bay connector is fully seated in the backplane.
3. Mutual swap: `<SUSPECT_SERIAL>` into the bay that held `<KNOWN_GOOD_SERIAL>`,
   and `<KNOWN_GOOD_SERIAL>` into the vacated bay. All four bays stay populated,
   so the old bay keeps a running link and remains a control. Do not leave the
   vacated bay empty: an empty bay proves nothing about the bay.
4. Photograph both swapped bays and record which serial now sits in which bay,
   outside Git.

Do not reseat the backplane in this window: it is a third variable in the same
power-down, and if the connector is shared across bays it also perturbs the three
links that serve as controls. It is its own work unit (see Out of scope).

No hot-plug: AOOSTAR states the 3.5-inch bays are not hot-swap, and the guest
owns the pool.

### Phase 4: first verification (within minutes of boot)

```bash
cat /sys/class/ata_link/link*/sata_spd
dmesg -T | grep -E 'ata[0-9]+.*link up|SATA link up'
smartctl -i /dev/disk/by-id/ata-<MODEL>_<SUSPECT_SERIAL> | grep -E 'Serial|current:'
smartctl -i /dev/disk/by-id/ata-<MODEL>_<KNOWN_GOOD_SERIAL> | grep -E 'Serial|current:'
journalctl -k -b | grep -c 'hard resetting link'
```

Expected on success: the suspect disk negotiates `6.0 Gbps` in the new bay and
the old bay reports `6.0 Gbps` with the known-good disk. After the swap `ata3`
and the `sdX` names have moved, so every claim must be keyed by serial, never by
device or link name.

Then prove the guest still sees the same disks, before starting it:

```bash
ls -l /dev/disk/by-id/ata-<MODEL>_<SUSPECT_SERIAL>
qm config <VM_STORAGE_ID> | grep -E '^scsi[0-9]+:'
qm start <VM_STORAGE_ID> && qm status <VM_STORAGE_ID>
```

Expected: the by-id link resolves to a device, the `qm config` lines are
byte-identical to Phase 2.5, and the status becomes `running`. Inside the guest,
re-attach with Import Pool (or `zpool import <POOL_NAME>`) and require
`zpool status` to show every vdev `ONLINE` with no resilver: a resilver means a
disk was not seen, which is a FAIL, not a detail.

### Phase 5: observation, scoped to workload instead of to hours

Hours are the wrong unit on this host: 18.3 clean hours were followed by 72
resets in 14 minutes in the same boot, so a quiet clock proves nothing.
Reproduce the load that preceded the burst, then judge the counters.

1. On the same day as the swap, run the load that produced the 14-minute burst
   (scrub, or a large sequential read plus the normal guest services) for at
   least 30 minutes.
2. Compare against Phase 1, with every command keyed by serial.
3. Attribute resets per link from the boot log instead of assuming a name.

```bash
smartctl -A /dev/disk/by-id/ata-<MODEL>_<SUSPECT_SERIAL> \
  | awk '/UDMA_CRC/{print "crc="$10}'
journalctl -k -b | grep 'hard resetting link' \
  | sed -E 's/.*(ata[0-9]+).*/\1/' | sort | uniq -c
```

Passive extension: leave the host alone for 7 days, re-read the same two commands
and record both verdicts in the work unit. Read-only, no host mutation.

### Phase 6: act on the decision model

Reseat or replace the cable, attempt the RMA, or open the AOOSTAR case, according
to the row that matched.
AOOSTAR response analysis and ranked options: [sata-aoostar-response-analysis.md](sata-aoostar-response-analysis.md).

Record the evidence bundle before any part is replaced: `smartctl -x` for the
suspect disk and for the bay's original disk, the kernel log with timestamps
covering the swap and the burst, the serial-to-bay map before and after, the
active-window and 7-day counter deltas, and a photograph of the connector. Then
schedule two read-only re-checks, at `+7` and `+30` days, and record both in the
work unit.

## Acceptance criteria

| Criterion | PASS condition |
|---|---|
| Pool baseline | `zpool status` captured in Phase 0 shows every vdev `ONLINE` before the swap |
| Bay map | `ata3` and `<SUSPECT_SERIAL>` resolved to a bay number by the LED test or a cable trace, recorded outside Git |
| Export | `zpool list` and `zpool status` in the guest printed `no pools available` before the VM stopped |
| Link speed | all four links `6.0 Gbps` at boot and at the 7-day re-read |
| CRC delta | `UDMA_CRC_Error_Count` delta `0` per serial across the active window and the 7-day re-read |
| Kernel noise | `0` `hard resetting link` for `<SUSPECT_SERIAL>` across the same windows, attributed per link from the boot log |
| Media | `5`, `187`, `197`, `198` still `0`; temperature at or below `40 C` |
| Guest | pool imports with every vdev `ONLINE` and no resilver in progress, and the storage VM reaches `running` on first boot |
| Config | `qm config` diff against Phase 2.5 is empty |
| LPM | `max_performance` on every port with a disk after reboot |

Any single failure keeps the work unit open; record the failing command and its
exit code rather than a prose verdict.

## Rollback

1. Power down again and return every disk to its original bay.
2. Restore nothing on the host: this plan changes no configuration.
3. If a cable or bay was replaced, keep the old part labelled with its bay number
   and photograph its connector for the support case.
4. Reboot the guest and confirm the pool imports, with every vdev `ONLINE`,
   before declaring rollback done.

## Out of scope

- Re-enabling SATA LPM. `max_performance` stays.
- Reseating the backplane-to-mainboard connector. Its own work unit: it is a
  separate variable from the bay swap and may perturb all four links.
- `pve-auto-hook.service`, which loops roughly every 22 s on this host and is not
  defined in this repository. Stop it as a separate work unit before relying on a
  clean measurement window.
- The inactive `<PBS_STORAGE_ID>` storage (`<PBS_HOST>:<PBS_PORT>`, no route).
  Separate issue.
- Kernel upgrade (no pinned target version). A reboot is part of this procedure
  anyway, so record the running kernel afterwards and upgrade deliberately, not
  incidentally.
- Any zpool or guest cleanup.

## Sources

Retrieved `2026-12-08` through firecrawl-local and raw GitHub.

| Source | What it establishes |
|---|---|
| <https://github.com/realworldtec/Aoostar-WTR/blob/main/docs/truenas-sata-lpm.md> | same model, drive in bay 3, thousands of `199`, link 6.0 -> 1.5; LPM off plus bay isolation, `ahci.mobile_lpm_policy=1` as the kernel layer |
| <https://github.com/realworldtec/Aoostar-WTR/blob/main/docs/smart-counters.md> | how to read `199`/`188`, that `199` must be judged by delta; the published case moved the drive between bays without reproducing the error and ended with a drive replacement that certified at zero |
| <https://www.kalstor.com/resources/guides/sata-crc-errors-cable-port-drive/> | isolation order: workload window, reseat, port/bay move, then the drive on an independent host |
| <https://github.com/OdinsEntropy/aoostar-wtr-pro-5825u-sata-passthrough-fix> | the separate WTR Pro dual-controller passthrough bug and its DKMS shim; not applicable here, because the disks are block-passthrough with no `hostpci` entry |
| <https://aoostar.com/collections/accessories> | no spare-parts catalogue: the accessories collection holds eGPU docks and no backplane or SATA board SKU, so there is no part number to cite in a support case |
| <https://aoostar.com/pages/contact-us> | `aoostar-shop@outlook.com` is the only support channel: no phone, no ticket portal, no parts store |
| <https://aoostar.com/pages/return-warranty-policy> | 30-day return and a 12-month warranty; shipping paid by the buyer beyond 6 months |
| <https://www.seagate.com/support/internal-hard-drives/enterprise-hard-drives/exos-X16/> | `ST14000NM001G` carries a 5-year limited warranty |
| <https://www.seagate.com/sg/en/support/kb/how-do-i-interpret-smart-diagnostic-utilities-results-203971en/> | Seagate does not support individual SMART attributes; only overall SMART status counts, and `SMART Status FAIL` is the replacement condition |
| <https://www.seagate.com/support/warranty-and-replacements/return-policy/> | SeaTools establishes eligibility before return; no-trouble-found drives are not eligible |
| <https://nascompares.com/review/aoostar-wtr-pro-nas-review/> | AOOSTAR states the 3.5-inch bays are not hot-swap, so contact wear from hot extraction is not the mechanism here |
| <https://pve.proxmox.com/pve-docs/qm.1.html> | `qm shutdown` is an ACPI power-button event that "should then proceed to a clean shutdown"; `qm stop` is "akin to pulling the power plug of a running computer and may damage the VM data"; `size=` is "purely informational and has no effect"; `serial=` is a synthetic serial up to 20 bytes |
| <https://pve.proxmox.com/wiki/Passthrough_Physical_Disk_to_Virtual_Machine_(VM)> | the supported attach form `qm set <vmid> -scsiN /dev/disk/by-id/ata-<MODEL>_<SERIAL>` and the rule that `/dev/sdX` names "should never be used, as this can change between reboots" |
| <https://github.com/systemd/systemd/blob/main/rules.d/60-persistent-storage.rules.in> | `by-id` is built from `ID_SERIAL` via `ata_id`, so it is port-independent; `by-path` is built from the PCI/port topology |
| <https://openzfs.github.io/openzfs-docs/man/master/8/zpool-export.8.html> | export unmounts all datasets and marks the devices exported so they can be moved and imported elsewhere |
| <https://api.truenas.com/v25.10/api_methods_pool.export.html> | `pool.export` takes `{cascade, restart_services, destroy}`, `destroy` defaults to `false`, and returns `null` on success |
| <https://www.truenas.com/docs/scale/25.10/scaletutorials/storage/managepoolsscale/> | Export/Disconnect is how a pool is moved to another system, and only destroys data when that option is selected |
| <https://www.truenas.com/docs/scale/25.10/scaletutorials/storage/importpoolscale/> | exported pools are re-attached with Import Pool; shutting the original system down prevents an "in use by another machine" error |
| <https://www.truenas.com/docs/scale/25.10/scaleuireference/systemsettings/enclosurescreensscale/> | the View Enclosure screen exists only on compatible TrueNAS hardware: enclosure and bay views are a hardware capability |
| <https://manpages.debian.org/bookworm/sg3-utils/sg_ses.8.en.html> | `sg_ses` operates on a SCSI Enclosure Services device, which is a device of its own, not a property of a SATA disk |
| <https://github.com/intel/ledmon/blob/master/doc/ledctl.pod> | SATA slot LEDs are driven by LED messages over SGPIO to a supporting backplane, and only Intel AHCI/SAS controllers are verified |

Related: [Proxmox operations](README.md).
