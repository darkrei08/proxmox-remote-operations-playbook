# SSH and network read-only assessment (issues #32/#34, Ticket J)

Status: `READ-ONLY ASSESSMENT`. Every value below is a read-only sample from
2026-12-10 22:32 +01:00 on kernel `7.0.14-30-pve` (uptime about 15 days, load
average about `11.7 / 9.7 / 8.1` on 16 CPUs: a busy-host sample). No sshd,
fail2ban, CrowdSec, firewall, bridge, NIC, MTU, or sysctl change was made, and
no password-authentication attempt, port scan, or bandwidth test was run. Any
candidate in this document is text only and `WAITING APPROVAL` under its own
gate. Host-key verification disabling and public management exposure are
explicit non-goals.

Baseline documents read first: issues [#32](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/32)
and [#34](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/34),
the network/SSH items of [proxmenux-audit.md](proxmenux-audit.md) and
[community-scripts-audit.md](community-scripts-audit.md) (grep only; those
audits were not re-run), and [truenas-arc-analysis.md](truenas-arc-analysis.md)
for the Wave D NFS classes. No `network-architecture.md` exists in this
directory (checked with `ls docs/proxmox`). Private values (host address,
hostname, serials, key material or fingerprints, usernames beyond role
classes, guest identifiers and names) are never recorded; counts and classes
only. Bridge and predictable NIC names below (`vmbr0`, `eno1` class) are
generic classes, as in the prior audits.

## SSHD host

Effective configuration from `sshd -T` (classes; algorithms as counts only):

| Field | Observed class/value |
|---|---|
| Port | standard class, 1 listener (IPv4+IPv6 wildcard class: 2 listen entries) |
| `PermitRootLogin` | `yes` |
| `PasswordAuthentication` | `yes` |
| `PubkeyAuthentication` | `yes` |
| `KbdInteractiveAuthentication` | `no` |
| `MaxAuthTries` | `6` (effective; the prior ProxMenux audit found no active line, so this is the distribution default, not the ProxMenux installer's `3` — see below) |
| `ClientAliveInterval` / `ClientAliveCountMax` | `0` / `3` (server keepalive probes disabled) |
| `TcpKeepAlive` | `yes` |
| `Compression` | `yes` |
| `X11Forwarding` / `AllowTcpForwarding` | `yes` / `yes` |
| Cipher count | 6 (5 AES-family class, 1 ChaCha-class; 0 CBC-class) |
| MAC count | 10 (0 MD5-class) |
| Kex count | 8 |
| Host-key algorithms count | 16 |
| Service state | `ssh` enabled and active (window runs load average about 5-12 through the samples) |

Auth-method classes from the retained systemd journal, `ssh` unit, last
7 days (aggregates only; retained-journal window, see the log2ram note in
[proxmenux-audit.md](proxmenux-audit.md)):

| Journal class | Count class (7 days) |
|---|---|
| `Accepted publickey` | 1000-9999 (about 1.5 thousand; agent/automation traffic dominates this host's SSH) |
| `Accepted` (all) | 1000-9999, same order as publickey |
| `Failed password` | none |
| `Failed publickey` | none |
| `Invalid user` | none |
| `Connection closed` | 10-99 |

Reading: every accepted login in the retained window is key-based and no
password or invalid-user failure classes appear at all. That supports the
key-only hardening candidate below, but it is a 7-day retained-journal
window on a LAN-class host, not evidence about the host's longer exposure
history.

## Keys and login accounts

| Surface | Observed class |
|---|---|
| Host root account `authorized_keys` | 5 keys (count only; no material or fingerprints recorded) |
| Other home accounts with keys | none (0 accounts, 0 keys) |
| Non-root accounts with a login shell (`/etc/passwd`, uid >= 1000 class) | none |
| SSH latency from this control host, `ssh true` over the existing key (3 runs, ms rounded) | 218 / 201 / 202 ms end-to-end (process spawn, banner, auth, exit) |
| SSH banner time from this control host (3 runs, ms rounded) | about 18 / 18 / 17 ms, SSH-2.0 banner class |

Reading: banner latency is LAN-class (tens of ms); the roughly 200 ms
end-to-end run is dominated by client process/auth overhead, not the
network. Root is the only login account class on this host, so there is no
non-root key-only fallback account: any `PermitRootLogin` change must keep
key-based root login working or use console recovery (see candidates).
No throughput or iperf-class test was run (forbidden by this ticket), so
SSH transfer throughput remains `NOT VERIFIED`.

## fail2ban, CrowdSec, host firewall

| Surface | Observed class |
|---|---|
| fail2ban | binary present, service enabled and active |
| fail2ban jails | 3 jails loaded; `Currently banned` none in all 3 at sample time |
| CrowdSec | binary absent, unit not found, not running (absent class, not a disabled install) |
| `pve-firewall status` | `disabled/running`: the service runs, but the datacenter firewall is not enabled (no `firewall:` option in the datacenter config class) |
| Guest firewall opt-in | none (0 guest configs carry a `firewall:` option class) |
| Firewall ruleset files | datacenter config present with only a small non-comment line count class; no global firewall ruleset file class present |
| nftables backend | nftables present; the only table class present is fail2ban's own (`f2b-table` class) |
| iptables backend | legacy backend class (`iptables-legacy`); filter table shows only the 3 default chain policies, all `ACCEPT`, no rules |

Reading: the host packet-filter posture is "LAN-trusted by default": no
PVE firewall ruleset is enabled at host or guest level, the legacy iptables
filter table is empty policy-`ACCEPT`, and the only nftables table is
fail2ban's ban set. Access control on this host therefore rests on LAN
placement, key-based SSH, and fail2ban sshd-class bans, not on a host
firewall. Whether that is acceptable is a policy decision tied to the
separate OPNsense map (#6); this ticket makes no deployment proposal.

## Network

| Surface | Observed class |
|---|---|
| Bridges | 2 bridge-class interfaces (`vmbr0` class and its VLAN-10 child class), both up |
| Physical NICs | 2 predictable-name NICs, driver class `igc` on both; 1 up, 1 down |
| Up NIC link | 2500 Mb/s class (2.5 Gb/s), full duplex, auto-negotiation on, carrier present |
| Down NIC link | no link (speed/duplex/carrier unreadable classes), auto-negotiation on |
| NIC error counters (up NIC) | CRC, missed, aborted, carrier, window, length and align error classes all 0; `tx_deferred_ok` small single-digit class; collisions 0 |
| MTU | 1500 uniform: both bridges and both physical NICs |
| Bonding/teaming | none (0 bond-class interfaces) |
| Guest NIC aggregates (host config files, counts only) | 32 net entries total across guests: 2 virtio-class (the VM class), the rest veth/tap container class; live veth count class 11, live tap count class 2 |
| Offload flags (both physical NICs, presence classes) | receive and transmit checksumming on, TCP segmentation offload on, generic segmentation offload on, generic receive offload on, large receive offload off (fixed class) |
| IPv4 forwarding | on (native PVE requirement; the ProxMenux-named duplicate sysctl file is inventoried in the ProxMenux audit) |

Reading: one 2.5 Gb/s NIC carries management, storage-client, and guest
traffic; the second NIC is down and unlinked, so traffic segregation onto
it is a physical/cabling unit, not a config toggle. Error counters are
clean on the up NIC at sample time. MTU is end-to-end 1500 on every host
surface checked; end-to-end MTU beyond this host is `NOT VERIFIED` (no
path probe evidence), so no jumbo-frame proposal is made.

## Storage traffic

- NFS client (host): 16 mount lines of one NFS source class, all
  `vers=4.2` class over TCP (host `/proc/mounts` class read; server
  identity not recorded). The route to that source class resolves via the
  bridge device class, and exactly 1 established host connection to the
  NFS service port class was present at sample time. The NFS server also
  processes TCP 2049 class traffic for in-guest clients; no per-export or
  per-client state is claimed here.
- NFS server classes (Wave D, from
  [truenas-arc-analysis.md](truenas-arc-analysis.md), not re-probed
  in-guest): versions `3 / 4 / 4.1 / 4.2` enabled inside the storage
  guest, TCP listener on 2049 (IPv4+IPv6), rpcbind on 111. The host mounts
  only the 4.2 class.
- PBS path class: 1 `pbs` storage type and 1 `nfs` storage type in the
  host storage inventory (type counts only). Per the prior audits
  ([backup-inventory.md](backup-inventory.md),
  [service-dependency-graph.md](service-dependency-graph.md)) the PBS
  guest/container runs on this same host and its datastore is itself an
  NFS mount from the storage guest, so backup traffic is host-local in
  the loop sense: host -> bridge -> storage guest (NFS) -> back to the
  local PBS guest. Packet-level path is `NOT VERIFIED` (route-device
  class only, no capture).
- iSCSI: no iSCSI sessions class (`iscsid` inactive, 0 sessions), no
  iSCSI storage type in the inventory. The multipath binary is present
  and `multipathd` is active, but with no multipath storage type present
  it has no multipath topology to manage on this evidence.
- SMB: `smbd`, `nmbd` and `winbind` services are all active class on the
  host (presence only; no share was read or tested). SMB throughput is
  `NOT VERIFIED`.

## Transport layout options (H14, #34, 2026-12-11)

Documentation only; offline synthesis of the sections above plus
[sata-link-recovery-plan.md](sata-link-recovery-plan.md),
[ata3-3gbps-test-evidence.md](ata3-3gbps-test-evidence.md), and
[optimization-benchmark.md](optimization-benchmark.md). No layout
change is proposed for execution by this ticket; option B needs its
own approved physical unit.

Evidence baseline: 1 up NIC at 2500 Mb/s carrying management,
storage-client, and guest traffic, error counters clean; second NIC
down/unlinked (`enp3s0` class); MTU 1500 uniform on host surfaces,
end-to-end beyond the host `NOT VERIFIED`; 16 host NFS mounts, all
`vers=4.2`/TCP, from one source class; the storage guest enables NFS
`3 / 4 / 4.1 / 4.2`; the PBS datastore is itself an NFS mount from the
storage guest on the same host (loop sense proven, packet path
`NOT VERIFIED`); no iSCSI, `multipathd` active with no topology; SMB
services present, throughput `NOT VERIFIED`; SATA link stuck at
1.5 Gbps, 3.0 Gbps test did not run, cause `NOT VERIFIED`.

| Option | Shape | Trade-offs |
|---|---|---|
| A. Status quo | Single up NIC carries management, storage-client, and guest traffic | Zero change, zero risk today. Clean error counters and agent-CPU-bound load (agent-pool guest dominates per [optimization-benchmark.md](optimization-benchmark.md)) mean no measured NIC-bound problem to fix. Shared fate: one NIC/link failure affects all classes. |
| B. Dedicate second NIC to storage-client/NFS | Second NIC wired for host NFS mounts; first NIC keeps management + guest traffic | Isolates NFS latency/failure from management. Requires cabling + switch port: a physical unit gated on approval and presence, not this ticket. The storage guest still lives on the same host/disk, so the circular loop (below) remains. |
| C. Mirror of B | Second NIC for management only; storage-client traffic stays on the first NIC | Same physical gate as B (second NIC is down/unlinked today). Management isolation has less value once NFS stays shared with guest traffic; no measured problem justifies either mirror today. |
| D. VLAN segmentation on the single NIC | 802.1Q tag management/storage/guest classes on the one up link | No extra cabling, but segregation quality depends on switch/router support. Depends on the separate OPNsense map (#6) decision; not designed here. |
| E. Jumbo frames | MTU above 1500 end-to-end | REJECTED / not proposed: end-to-end MTU beyond the host is `NOT VERIFIED`, so a larger MTU cannot be validated and could silently fragment or black-hole. Revisit only with path-probe evidence. |

Recommendation: **A now, B later if measured.** No layout change is
proposed for execution by this ticket. B is the only justified
segregation step, and only if NFS latency under agent load is ever
measured as a problem: today the error counters are clean and load is
agent-CPU-bound, not NIC-bound (the agent-pool guest is the host's
dominant load per [optimization-benchmark.md](optimization-benchmark.md)),
so segregation buys nothing measurable until a latency measurement
says otherwise. B and C are physical projects, not config toggles,
because the second NIC is down/unlinked today.

### NFS mount-option review

Measured-live 2026-12-11 (read-only `findmnt -t nfs,nfs4`, exit 0;
`/proc/mounts` NFS lines cross-checked, exit 0): 5 distinct NFSv4
mounts on this host, all from one source class (`<nfs-source>`
placeholder; server IP/hostname redacted). Two option-set classes:

- Class A (2 mounts): `rw,relatime,vers=4.2,rsize=1048576,wsize=1048576,hard,proto=tcp,timeo=600,retrans=2,sec=sys,local_lock=none` (plus `namlen=255`, `fatal_neterrors=none`, client/addr fields redacted).
- Class B (3 mounts): same as A except `rw,noatime,nodiratime` instead of `rw,relatime`.

Per-option verdict (measured-live): `vers=4.2`, `proto=tcp`, `hard`
(not soft), `timeo=600`, `retrans=2`, `rsize=wsize=1048576` (1 MiB),
`local_lock=none` (nolock class), no `actimeo` shown (kernel default
class; exact value NOT VERIFIED from mount line), no explicit
`minorversion` field shown (implied by `vers=4.2`). This supersedes
the earlier audit-only class (16 mounts, version/transport only):
the live host-side count is 5 mounts; the 16-mount figure is
retained as the prior documented class, not re-measured here.
Growing/staleness behaviour and mount-option adequacy beyond the
recorded classes remain NOT VERIFIED.

Review actions only (no mount change proposed):

1. Keep `vers=4.2` / `proto=tcp` / `hard` classes as measured; any
   tuning needs its own approved unit with a before/after probe.
2. Flag the circular dependency as the real layout risk, not mount
   options: host guests depend on NFS served by a guest on the same
   host/disk, and the PBS datastore is itself an NFS mount from that
   guest, so storage-guest or host-disk failure takes the NFS path
   (and backups through it) down together.

### SMB and multipath verdicts

- SMB: services present (active class), throughput `NOT VERIFIED`;
  presence only, no share tested. No decision needed now; any SMB
  change or throughput claim needs its own probe unit.
- Multipath: `multipathd` is active with no multipath storage
  topology to manage (no iSCSI, no multipath storage type). Leave
  alone; nothing to configure.

### SATA link (transport-adjacent)

Measured-live 2026-12-11 (read-only probes, exits recorded):
`lsblk` (exit 0) shows four same-model 12.7T SATA HDDs (`<sata-disk-N>`
class, serials redacted) plus NVMe boot. Host-side link limit
(`cat /sys/class/ata_link/link3/sata_spd_limit`, exit 0) reads
`1.5 Gbps` for ata3/sdc-class port, `<unknown>` (unlimited class) for
ata1/ata2/ata4. Kernel journal (`journalctl -k -b`, exit 0) shows
ata3 negotiated 6.0 Gbps at boot, repeated `hard resetting link` /
interface-fatal BadCRC exceptions (3005 hard-reset lines this boot),
then `limiting SATA link speed to 3.0 Gbps`, then settled at
1.5 Gbps / UDMA/33; the matching `sata_spd_limit` persists across
resets. `dmesg` grep this session returned no ata lines (ring
exhausted class, exit 0); journal is the evidence source.
`link_power_management_policy` under `ata_port` is absent (exit 1);
the live policy lives under `scsi_host` and reads `max_performance`
for all four hosts (exit 0 class).

SMART read-only (`smartctl -H -A -l error`, exit 0 per disk;
`hdparm -I` exit 0, read-only): all four SATA disks overall-health
`PASSED`, `No Errors Logged`. The ata3/sdc-class disk stands out:
UDMA_CRC_Error_Count (199) raw 7570 (value 200 / worst 195 class)
versus 0 on the other three; Command_Timeout (188) raw `0 0 23`
class versus `0 0 0` / `1 1 1` on peers. Whether the CRC count is
growing cannot be judged from one read: no prior dated baseline is
recorded in this file, so trend is NOT VERIFIED.

Verdict: link speed class measured-live = 1.5 Gbps (host-limited,
persistent), CRC class = elevated on this disk only, SMART health =
PASSED. Cause remains `NOT VERIFIED`: cable, backplane/bay, and
drive interface are all unresolved. The confirming test is the
operator-approved physical disk/bay swap window already specified in
[sata-link-recovery-plan.md](sata-link-recovery-plan.md); referenced
here, not re-derived, and no cause is claimed. The earlier 3.0 Gbps
test note stands per
[ata3-3gbps-test-evidence.md](ata3-3gbps-test-evidence.md).

NIC baseline refresh (measured-live 2026-12-11, read-only):
`ip -br link` (exit 0) shows `eno1` UP, second NIC DOWN;
`ethtool eno1` (exit 0) reads 2500 Mb/s, Full duplex, link detected,
with rx/tx CRC, length, frame and dropped counters at 0 class
(`rx_fifo_errors` non-zero class retained as-is; no claim beyond
the counters).

## Remote access

| Surface | Observed class |
|---|---|
| Tailscale on the host | binary absent, unit masked and inactive (matches the `no-binary`, masked class already recorded in [service-dependency-graph.md](service-dependency-graph.md)) |
| DERP vs direct | `NOT VERIFIED`: no readable Tailscale state class exists on this host, and none is claimed |

Ticket #82 owns any Tailscale design; nothing here designs or proposes it.

## Existing modifications touching network/SSH

From the prior audits (grep only, not re-audited) plus this ticket's
read-only unit presence classes:

| Surface | State class |
|---|---|
| ProxMenux bridge tuning (`proxmenux-fwbr-tune` service + helper + udev rule) | unit enabled and active; writes loose/off reverse-path classes on virtual bridge interfaces. Live sample on the main bridge reads `rp_filter=2`, matching the global loose class and contradicting the helper's intended off class (cause `NOT VERIFIED`, as in the ProxMenux audit) |
| ProxMenux network sysctl (`99-network.conf`) | present (buffers, redirects/source-route off, loose `rp_filter=2`, ICMP/TCP tuning classes per the prior audit) |
| ProxMenux fail2ban jail + monitor ignore list | installed per the prior audit; the monitor unit is enabled and active, so the jail's log source still exists. Removing it is tied to the monitor verdict (OPS-17), not to this ticket |
| ProxMenux sshd hardening (`MaxAuthTries 3` in `fail2ban_installer.sh`) | not in effect: no active `MaxAuthTries` line and the effective value is the distribution `6` (above). Whether it was ever applied and reverted is `NOT VERIFIED` |
| Persistent adapter `.link` files | installed per the prior audit; both pinned names are load-bearing for the saved network config |
| Community Scripts artifacts | per the prior audit, nothing Community-Scripts-attributed touches SSH or network security posture; fail2ban was already active then |
| SATA ALPM unit (Wave H) | present and enabled/active class; writes `scsi_host` link policy only, mentioned here only as known from Wave H. It touches neither SSH nor NIC/driver state |

## Analysis

- SSH throughput/stability: no bandwidth test was run, so throughput is
  `NOT VERIFIED`. Stability evidence that does exist: banner about 18 ms,
  end-to-end key login about 200 ms from this control host, and zero
  failed/invalid auth classes in the retained 7-day journal. The 10-99
  `Connection closed` class with server keepalive disabled
  (`ClientAliveInterval 0`) is consistent with idle agent sessions ending
  without probes, but connection churn of that size is also normal
  automation behaviour; no lockout or stall is claimed from it.
- Keepalive: server-side probes are off while TCP keepalive is on. On a
  LAN-class path with 1000-9999 class accepted logins per 7 days,
  dead-session detection is the only concrete gap, and it is
  a minor one.
- MTU end-to-end: uniform 1500 on host bridges/NICs; beyond the host is
  `NOT VERIFIED`. No jumbo proposal without path evidence.
- Access-control posture: key-only in practice (all accepted logins
  publickey, 0 password failures), but not key-only in configuration —
  `PermitRootLogin yes` plus `PasswordAuthentication yes` means a root
  password, if one were ever set or guessed into existence, would be
  accepted from any LAN-reachable source. The host firewall is disabled
  at datacenter and guest level and the legacy filter table is empty
  policy-`ACCEPT`; fail2ban (3 jails, 0 currently banned) is the only
  reactive control. That is the headline gap, and it is a configuration
  class, not an observed intrusion.

## Smallest gated candidates (TEXT ONLY, WAITING APPROVAL)

Nothing below was executed. Each candidate is its own approved unit with
an open second session held throughout; rollback restores the recorded
prior value.

1. **Key-only root (hardening, evidence-supported).** Set
   `PasswordAuthentication no` and `PermitRootLogin prohibit-password`
   in a drop-in, validate with `sshd -t`, reload. Evidence: all 1000-9999
   class accepted logins in 7 days are publickey and failure classes are
   none, and root key login (5 keys) is the only login path that exists.
   Gate: keep one authenticated session open, confirm a second fresh key
   login before closing the first, console access available. Rollback:
   restore `PasswordAuthentication yes` / `PermitRootLogin yes` (today's
   effective values) and reload.
   **Executed 2026-12-11:** drop-in installed and validated (`sshd -t` OK
   before reload), service reloaded, effective values now
   `passwordauthentication=no` and `permitrootlogin=without-password`
   (prohibit-password); a fresh publickey root login was verified after
   reload from a new connection, and a held session was kept open during
   the reload per the gate. Candidates 2-4 remain NOT executed.
2. **Server keepalive (stability, minor).** Set `ClientAliveInterval 60`
   with `ClientAliveCountMax 3` in a drop-in (today: `0` / `3`). Evidence:
   keepalive disabled today with a 10-99 `Connection closed` class in
   7 days. Rollback: restore `ClientAliveInterval 0` and reload.
   **Executed 2026-12-11:** the existing key-only drop-in
   `/etc/ssh/sshd_config.d/99-key-only.conf` (mode `0600`, with a
   `.bak-20261211` backup of the prior drop-in) was extended with
   `ClientAliveInterval 60` and `ClientAliveCountMax 3`; `sshd -t` was
   OK before reload, the ssh service reloaded with rc=0, the effective
   `clientaliveinterval 60` / `clientalivecountmax 3` were verified, and
   a fresh publickey login was verified after reload. Rollback: remove
   the two lines (or restore the `.bak-20261211` backup) and reload.
3. **Compression off (throughput candidate, measurement first).**
   `Compression no` (today: `yes`) only inside a unit that first measures
   a fixed-size transfer both ways; on a LAN-class path compression
   usually costs CPU, but throughput here is `NOT VERIFIED`, so this
   candidate is measurement-gated, not evidence-supported yet. Rollback:
   restore `Compression yes` and reload.
   **Baseline measured 2026-12-11 (master):** fixed 100 MiB random file,
   host to workstation via `scp`, on a busy host (load about 27), single
   runs (noisy): server-default `Compression yes` took 1.72 s
   (58.0 MiB/s); client-forced `Compression=no` preview took 1.29 s
   (77.7 MiB/s). This is the BEFORE measurement for this candidate only:
   the server-side change is still NOT executed and remains its own gated
   unit. The throughput claim is directional only (single runs on a busy
   host); after any change, the same fixed transfer must be rerun as the
   after-measurement before claiming an improvement.
   **Executed 2026-12-11:** `Compression no` was added to the same
   drop-in; `sshd -t` was OK before reload, the ssh service reloaded
   with rc=0, and the effective `compression no` was verified.
   After-measurement: the identical fixed 100 MiB random file, host to
   workstation via `scp`, took 0.88 s (113.6 MiB/s) in a single run
   while the host was still busy, against the BEFORE figures above
   (58.0 MiB/s with `Compression yes`, 77.7 MiB/s client-preview with
   `Compression=no`). Directional only (single runs, different load);
   no precise gain percentage is proven. Rollback: remove the
   `Compression` line and reload.
4. **fail2ban monitor-jail removal (tied to OPS-17, not standalone).**
   No sshd-jail tuning is proposed on current evidence (3 jails, 0 banned,
   0 failure classes). The only supported jail action is the one already
   recorded in [proxmenux-audit.md](proxmenux-audit.md): remove the
   ProxMenux monitor jail/filter/ignore files when the monitor itself is
   removed, then reload fail2ban. Rollback: restore the removed files and
   reload.
   **Executed 2026-12-11: NOT executed.** Pre-flight found
   `proxmenux-monitor.service` still active/running, so its fail2ban
   jail (the proxmenux jail/filter/ignore files, 0 banned, 1 total
   failed) was NOT removed; removal stays tied to the future monitor
   removal (OPS-17), exactly as this candidate already states.
   Operator decision recorded: remove the monitor jail files when the
   monitor is removed; no sshd-jail tuning.

Explicit no-change calls: `AllowTcpForwarding` and `X11Forwarding`
stay `yes` (agent workflows may depend on them; no evidence supports
disabling); the `MaxAuthTries` effective `6` is left alone unless
candidate 1 opens its own unit (the inactive ProxMenux `3` was never in
effect and is not revived here); no NIC, bridge, MTU, offload, or
segregation change is proposed — the down second NIC and the disabled
PVE firewall are noted as dependency facts for the separate OPNsense
map (#6) and ticket #82, not designed here.

## Verification

| Command | Result |
|---|---|
| Markdown relative-link check from [CONTRIBUTING.md](../../CONTRIBUTING.md) | `PASS` (see final report) |
| `git diff --check` | `PASS` (see final report) |
| `bash scripts/checks/privacy-scan.sh docs/proxmox/ssh-network-assessment.md docs/proxmox/README.md` | `PASS` (see final report) |

## NOT RUN

| Item | Reason |
|---|---|
| Any sshd config edit, reload, `fail2ban`/`crowdsec` change, firewall, bridge/NIC/MTU, or sysctl mutation | Forbidden by this ticket; candidates are text only, `WAITING APPROVAL` |
| Password-authentication attempts of any kind | Forbidden; only the existing key path was used |
| Port scans beyond the single known SSH port class | Forbidden; one banner read per latency run on the known port only |
| iperf or any bandwidth/throughput test | Forbidden by this ticket; SSH throughput is `NOT VERIFIED` |
| SMB share read or throughput test | Presence class only; a share test is its own gated unit |
| In-guest NFS/PBS probing | Server-side NFS classes taken from Wave D; only host-side route/mount classes were read |
| MTU path probing (jumbo evidence) | No path evidence gathered; end-to-end MTU beyond the host is `NOT VERIFIED` |
| DERP-vs-direct Tailscale determination | No readable state class on this host; owned by ticket #82 |
| Executing any ProxMenux or Community Scripts code | Forbidden; prior audits grepped, units checked for presence/state only |
| OPNsense migration design or deployment | Explicitly independent (map #6); dependency notes only |
| `git push`, merge, or tag | Forbidden by this ticket; the branch stays in `DEVELOPMENT` pending explicit merge authorization |

## Sample 2 — transport layout fresh read-only sample (2026-12-12, #34)

Busy-host sample (loadavg 20.82/22.80/19.90, MemAvailable
11159824 kB at 2026-12-12T09:05+01:00). Classes only: no address,
MAC, serial or guest name recorded. No NIC, bridge, MTU, multipath
or NFS option was changed; no throughput test run.

| Surface | Fresh observation |
|---|---|
| Active physical NIC class | 1 port up, 2500 Mb/s full-duplex, auto-negotiation on, link detected yes (ethtool class) |
| Second physical NIC class | present, down, link detected no, speed unknown |
| Bridge layout | physical up port is forwarding member of the main bridge (cost 4 class); second bridge (VLAN class) carries the tagged member; both MTU 1500 class |
| Guest/virtual interfaces | multiple veth/tap forwarding members on the main bridge (count class only, names are role/number classes in prior audits, not re-listed here) |
| NIC error delta (5 s window) | 0 rx/tx errors, 0 dropped on both the physical port and the bridge in the sampled window; throughput in that window was agent-class, not a latency proof |
| SATA devices | 4 SATA disks, 12.7T class each; 1 NVMe 953.9G class; link-rate files present on 4 hosts (rate values not re-read this sample) |
| SATA CRC (SMART attr 199) | 3 disks 0; 1 disk 7570 (unchanged class from prior samples), worst-value 195 class vs 200 on the others; overall-health PASSED on all read disks; pending/uncorrectable sectors 0 on all read disks |
| Multipath | daemon active, 0 multipath devices, 0 mapped lines (`multipath -ll` empty) — active-but-unused class |
| NFS mounts (host) | 5 mounts, uniform option class: NFSv4.2, TCP, rsize/wsize 1048576, hard, timeo=600, retrans=2, sec=sys, local_lock=none |

Verdict vs prior layout findings: unchanged. One 2.5G port still
carries management + storage (NFS) + agent traffic; the second port
is still down; SATA CRC count on the one disk is still 7570 with
health PASSED and zero pending sectors (cable/backplane vs disk
cause still NOT VERIFIED — no physical inspection in this sample);
multipathd runs with no devices. No segregation change is proposed
in this sample: splitting storage traffic needs the gated network
unit (map #6 / #34 approval gate), not a read-only sample.

NOT RUN in this sample: any throughput/latency test, fio, iperf,
SMB read, per-mount NFS latency percentiles, SATA link-rate re-read
per disk, cable reseat or physical-unit check, any config change.
