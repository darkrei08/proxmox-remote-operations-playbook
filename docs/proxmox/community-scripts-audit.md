# Community Scripts audit

Read-only audit of Community Scripts artifacts present on the `pve.example`
host (Proxmox VE 9.3.1, running kernel `7.0.14-30-pve`) and of the upstream
helpers prioritised for this ticket. Status: documentation only. No helper
script was executed, no post-install script was run, nothing was installed,
updated or removed on the host, and no host file was written.

- Local issue: <https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/29>
- Reconciles against: [host-optimization-audit.md](host-optimization-audit.md)
  section "Software and services"
- Disk health detail is not re-audited here: see
  [ata3-monitoring-evidence.md](ata3-monitoring-evidence.md). Only the
  installed copy's identity is recorded.
- ProxMenux ownership is decided in OPS-17. This document only attributes
  overlap and marks those rows as an OPS-17 handoff.

Evidence labels are `VERIFIED` (read directly on the host or in the upstream
file named), `NOT VERIFIED` (searched for, but not established), and
`PROPOSED` (a verdict or a future action, not an executed change).

## Upstream identity

`VERIFIED` via `gh api` on 2026-12-10:

| Item | Observed |
|---|---|
| Repository | `community-scripts/ProxmoxVE`, default branch `main`, pushed 2026-12-10 |
| License | MIT. Read from the `LICENSE` file at the repository root: "MIT License", copyright "2021-2026 tteck \| community-scripts ORG". Not taken from a README claim |
| Catalogue site | <https://community-scripts.org/>; script pages exist for `disk-health`, `microcode`, `kernel-clean`, `update-lxcs`, `scaling-governor`, `pve-ups`, `scrutiny` and `proxmox-backup-server` (HTTP 200). No page was found for a ZRAM, ZSWAP, temperature, storage-diagnostics or security-maintenance script (HTTP 404 on the obvious slugs) |
| log2ram upstream | `azlux/log2ram`, MIT read from its `LICENSE` file; not a Community Scripts project |
| ProxMenux upstream | `MacRimi/ProxMenux`, GPL-3.0 read from its `LICENSE` file. Owned by OPS-17 |

Per-file pins below are the blob id (`sha`) and the last commit touching the
path on `main`, both read with `gh api repos/community-scripts/ProxmoxVE/contents/<path>`
and `.../commits?path=<path>&per_page=1`. A blob id pins content, not
provenance on this host: nothing on the host records which upstream revision
was copied.

## Host inventory

`VERIFIED` read-only over SSH (`ls`, `sha256sum`, `head`/`tail`, `grep`,
`systemctl cat/list-unit-files/is-enabled/is-active`, `crontab -l`,
`dpkg -l`, `pveversion`). Sizes are bytes, dates are host mtimes.

### Helper scripts

| Path | Size | Modified | SHA-256 (first 16) | Identity |
|---|---:|---|---|---|
| `/usr/local/bin/disk-health.sh` | 1292 | 2026-12-08 | `156be8340def5fa3` | Local ATA collector variant. Shorter and older than the repository copy in `scripts/proxmox/disk-health.sh` (245 lines); the installed head shows no hwmon temperature snapshot yet |
| `/usr/local/bin/update-lxcs.sh` | 3545 | 2026-04-27 | `198dee922c00141d` | Community Scripts LXC updater worker variant. Header credits community-scripts ORG and names `cron-update-lxcs.sh` as its installer; content differs from the current upstream worker (see matrix) |
| `/usr/local/bin/menu` | 11151 | 2026-11-24 | `cad885cc12512393` | ProxMenux launcher, header "Version 1.2", GPL-3.0; `/usr/local/share/proxmenux/version.txt` reads `1.2.8`. OPS-17 handoff |
| `/usr/local/bin/pve-apply-hookscript.sh` | 1650 | 2026-10-04 | `cb5179912e9184ea` | Local, no Community Scripts header. Applies a dependency-check hookscript to guests that have none |
| `/usr/local/bin/pve-remove-nag.sh` | 1146 | 2026-12-05 | `7770c50c64229e09` | Local, no Community Scripts header. Patches the web UI subscription nag in place |
| `/usr/local/bin/log2ram` | 5176 | 2026-11-25 | `c23e1c4c4a04f87c` | azlux log2ram, MIT per `/etc/log2ram.conf`. Configuration: `SIZE=512M`, `ZL2R=false` (plain tmpfs), `PATH_DISK="/var/log"` |
| `/usr/local/bin/iptag-run` | 232 | 2026-12-05 | `777b10fe4ef6054b` | Thin shim exec-ing `/opt/iptag/iptag`; the tool behind it is an enabled systemd service (unit shipped under `/usr/lib/systemd/system/`) |
| `/usr/local/bin/lynis` | 42 | 2026-09-05 | `13f2739d9dfbe38e` | Shim into `/opt/lynis`; `lynis --version` reports 3.1.8. Not a Community Scripts artifact |
| `/usr/local/bin/uninstall-log2ram.sh` | 715 | 2026-09-05 | not hashed | Non-executable leftover next to log2ram |
| `/usr/local/bin/patchmon-agent` | 11673762 | 2026-05-09 | not hashed | Binary, running service. Not a script and not Community Scripts; recorded here only because it shares the directory |
| `/usr/local/sbin/proxmenux-fwbr-tune` | 857 | 2026-11-25 | `fb5b7f31e75b30f` | ProxMenux helper (header). OPS-17 handoff |

`/usr/local/sbin` holds only that one helper. No other Community Scripts
helper was found in either directory (`VERIFIED` from the full listings).

### Schedules and units

`VERIFIED`:

- Root crontab: one entry, `0 0 * * 0 /usr/local/bin/update-lxcs.sh >>/var/log/update-lxcs-cron.log 2>&1`
  (weekly Sunday 00:00). `/etc/update-lxcs.conf` exists with an empty
  `EXCLUDE=` list, so no guest is excluded by configuration.
- `/etc/cron.d/disk-health`: daily `17 6 * * * root /usr/local/bin/disk-health.sh`.
- `/etc/cron.d/log2ram-auto-sync`: ProxMenux-owned watcher calling a
  ProxMenux `log2ram_watch.sh` every ten minutes. OPS-17 handoff.
- Remaining `/etc/cron.d` entries (`e2scrub_all`, `sysstat`, `vzdump`,
  `zfsutils-linux`) are distribution or Proxmox defaults, not helpers.
- systemd, all enabled: `log2ram.service` (active, `/var/log` is a 512M tmpfs
  mount), `log2ram-daily.timer` (active; a ProxMenux drop-in overrides the
  schedule to every six hours), `sata-lpm-max.service` (active, local unit
  forcing SATA link power management to `max_performance`),
  `proxmenux-fwbr-tune.service` (active, plus a udev rule calling the sbin
  helper for `fwbr*`/`fwln*`/`fwpr*`/`tap*` interfaces), and
  `proxmenux-monitor.service` (enabled, OPS-17 handoff).
- Hookscript state: guests carry
  `hookscript: <snippet-storage>:snippets/dependency-check.sh`, and that
  snippet polls TCP dependencies before start. `/etc/default/pve-auto-hook`
  exists with an empty `IGNORE_IDS=`.
- Nag patch state: `NoMoreNagging` is present in both files that
  `pve-remove-nag.sh` edits, so the patch is currently applied.
- PBS container: `/etc/motd` inside the PBS guest reads "Proxmox-Backup-Server
  LXC Container" and its `/root/.bashrc` carries a
  `# __cs_term_setup: community-scripts terminal init` line. No helper script
  sits in that guest's `/usr/local/bin`. The guest was created by the
  Community Scripts installer pinned historically in
  [pbs-verification.md](pbs-verification.md); the full contents of that
  terminal-init block are `NOT VERIFIED` (only the marker line was read).

### Reconciliation with host-optimization-audit.md

| Older claim | Current observation | Verdict |
|---|---|---|
| Six helpers in `/usr/local/bin` | Same six present, plus `iptag-run`, the `lynis` shim, `patchmon-agent` and `uninstall-log2ram.sh`; one more helper in `/usr/local/sbin` | superseded by the table above |
| Cron: weekly `update-lxcs.sh`; `/etc/cron.d/disk-health` | Unchanged, plus ProxMenux's `/etc/cron.d/log2ram-auto-sync` | confirmed with one addition |
| systemd: `sata-lpm-max`, `proxmenux-fwbr-tune`, `log2ram-daily.timer` | All present and enabled, plus `log2ram.service`, `proxmenux-monitor.service`, `patchmon-agent.service`, an enabled `iptag` unit, a fwbr udev rule and ProxMenux drop-ins overriding the log2ram units | superseded; the ProxMenux parts go to OPS-17 |
| Running: ProxMenux monitor, `patchmon-agent`, `fail2ban`, `log2ram` | Still true; `smartmontools` is also active with `DEVICESCAN` | confirmed |
| No temperature data (`lm-sensors` absent) | `libsensors-config` is installed but there is no `sensors` binary; package temperatures are still `NOT VERIFIED` | confirmed in substance |
| zswap configured but not active, no zram | Unchanged: zswap parameters exist with `enabled=N`, no `/dev/zram*`, swap is the plain partition device | confirmed |

## Upstream comparison

What each prioritised upstream script changes on a host. All rows `VERIFIED`
by reading the file at the named path; nothing was executed.

| Topic | Upstream source | Pin | What it changes |
|---|---|---|---|
| Disk Health | `tools/pve/disk-health.sh` | blob `fa12746aedce`, last commit `823e026952f5` 2026-10-01 | Interactive whiptail report. Installs `smartmontools`/`nvme-cli` on demand with `apt-get`, collects SMART per disk, offers a short SMART self-test. It is not a cron collector and writes no daily log |
| AMD microcode | `tools/pve/microcode.sh` (and `tools/pve/pbs-microcode.sh` for a PBS host) | blob `b4a3541a0ae1`, last commit `823e026952f5` 2026-10-01 | Lists `.deb` files in the Debian pool over HTTPS, downloads the chosen one with `curl`, installs it with `dpkg -i`. Bypasses apt pinning and version comparison |
| CPU scaling | `tools/pve/scaling-governor.sh` | blob `49ab7189d171`, last commit `11acd8db754d` 2026-11-03 | Writes the chosen governor to `/sys/devices/system/cpu/cpu*/cpufreq/scaling_governor`; optionally installs an `@reboot` crontab entry to re-apply it after boot |
| Kernel cleanup | `tools/pve/kernel-clean.sh` | blob `98351a487f14`, last commit `823e026952f5` 2026-10-01 | Lists installed versioned `proxmox-kernel-*` packages except the running one, then `apt-get purge -y`, `apt-get autoremove -y` and `update-grub` |
| LXC updater | `tools/pve/cron-update-lxcs.sh` (installer) and its worker `tools/pve/update-lxcs-cron.sh`; interactive variant `tools/pve/update-lxcs.sh` | worker blob `3e818be58946`, last commit `deb17387c8f5` 2026-12-02; installer blob `a3365a786487`, same commit | Downloads the worker once for review, stores it at `/usr/local/bin/update-lxcs.sh`, writes `/etc/update-lxcs.conf` and the Sunday 00:00 cron entry. The worker starts stopped containers, upgrades them with their native package manager, then shuts them down again |
| Temperature monitoring | no dedicated upstream script found | none | Tree search and catalogue slugs found no temperature/sensor helper. The closest upstream pieces are the SMART temperature inside Disk Health and Scrutiny below |
| ZRAM | no upstream script found | none | No `zram` path in the repository tree and no catalogue page. `NOT VERIFIED` beyond that search |
| ZSWAP | no upstream script found | none | No `zswap` path in the tree, no catalogue page, and a code search for `zswap` in the organisation returned no hits. `NOT VERIFIED` beyond that search |
| Storage diagnostics | `tools/pve/scrutiny-collector.sh` | blob `30c1b9fd628e`, last commit `aa765b76304d` 2026-11-20 | Downloads a `scrutiny-collector-metrics` binary from `AnalogJ/scrutiny` releases, installs a systemd service plus a 15-minute timer, and sends SMART data to an external Scrutiny UI |
| Security maintenance | `tools/pve/post-pve-install.sh` is the nearest upstream tool; no dedicated security-maintenance script found | blob `2decf88f5a24`, last commit `be59785953c7` 2026-11-28 | Changes apt repositories and nag settings, reinstalls UI packages, can toggle HA/Corosync and reboot. Already classified `BLOCKED` in [retention-plan.md](retention-plan.md); not a maintenance agent |
| UPS / NUT | `ct/pve-ups.sh` with `install/pve-ups-install.sh` (an LXC application, not a host helper) | builder blob `1e0962c1f789`, last commit `5515363c848c` 2026-09-29; installer blob `460850883095`, last commit `1b714dceda4a` 2026-08-28 | Creates a container, deploys `ffind-dev/pve-ups` with `uv`, installs its systemd units including agent path/timer units. The licence of the underlying `pve-usv` project is `NOT VERIFIED` (its `LICENSE` was not read) |

All upstream files above carry the repository MIT header except where noted;
the licence evidence is the root `LICENSE` file, read directly.

## Matrix

Installed state: `INSTALLED` (present as found), `VARIANT` (present but not
identical to current upstream), `ABSENT`, or `NOT VERIFIED`. Verdicts are
`PROPOSED`; applying any of them is a separate approved unit.

| Script / topic | Installed state | Upstream source | Licence | PVE 9.3.1 compatibility | Side effects and dependencies | Overhead | Overlap | Rollback | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| `disk-health.sh` (host copy) | VARIANT | Local collector; upstream `tools/pve/disk-health.sh` is a different, interactive tool | MIT (upstream) | Local copy runs today from cron; upstream tool has no version gate beyond `pveversion` existing | Local copy: `smartctl` only. Upstream installer would apt-install `smartmontools`/`nvme-cli` | Negligible, one daily run | Overlaps native `smartmontools`/`smartd` and the repository copy | Restore the previous file from the repository | UPDATE to the repository copy (which adds hwmon/SMART temperatures) in a separate unit; do not switch to the interactive upstream tool |
| `update-lxcs.sh` + cron | VARIANT, older than upstream | `tools/pve/update-lxcs-cron.sh` worker, blob `3e818be58946` | MIT | No explicit PVE version gate in the worker; it drives `pct` | Starts stopped guests, runs a full native upgrade (`dist-upgrade` on Debian family), deletes the `EXTERNALLY-MANAGED` marker, shuts guests down again, runs the patchmon report where present. Empty `EXCLUDE=` means every guest is in scope | Guest downtime window during start/upgrade/shutdown; log file grows | Overlaps the guests' own update agents (`patchmon-agent` reports are triggered after upgrades) | Remove the cron entry and the local copy; guests keep whatever was upgraded | UPDATE candidate: diff the installed 3545-byte copy against the pinned upstream worker (5951 bytes, 2026-12-02) and re-pin deliberately, with exclusions reviewed first. Not executed here |
| `menu` | INSTALLED | ProxMenux | GPL-3.0 | `NOT VERIFIED` here | Launches the ProxMenux tree under `/usr/local/share/proxmenux` | Interactive only | — | — | NOT VERIFIED, OPS-17 handoff |
| `pve-apply-hookscript.sh` | INSTALLED (local) | none found in Community Scripts; local script plus a local snippet | local, no licence header read | Works against the current guest configs (`VERIFIED`) | `qm set`/`pct set --hookscript` on every guest without one; respects `IGNORE_IDS=` (currently empty); never overwrites an existing hookscript | One-shot, on manual run; no schedule found | Overlaps ProxMenux's `cleanup_gpu_hookscripts.sh` in purpose only | `pct set`/`qm set -delete hookscript` per guest, then remove the snippet | KEEP as a local script. It is not upstream Community Scripts code, so no upstream update path exists |
| `pve-remove-nag.sh` | INSTALLED, patch currently applied | none traced byte-for-byte; the same class of UI patch appears in upstream `post-pve-install.sh` | local, no licence header read | Patch is overwritten whenever `proxmox-widget-toolkit` or the mobile GUI package is upgraded; the script is not scheduled, so the effect silently disappears on upgrade | `sed -i` edits two package-owned UI files; suppresses the subscription nag only, no security control | None at runtime | None | Reinstall the two owning packages | REMOVE (proposed): a package-owned-file patch with no schedule and no upstream pin is the fragile kind of hack this audit exists to flag. Reinstalling the packages restores stock UI behaviour |
| `log2ram` (azlux core) | INSTALLED | `azlux/log2ram` | MIT | Distribution service, unaffected by PVE version; `VERIFIED` mounted at 512M | `/var/log` lives in RAM tmpfs (`ZL2R=false`); logs are lost on power failure until synced; ProxMenux drop-ins and its watcher cron sit on top | 512M RAM reserved at boot | Overlaps journald-on-disk practice and the ProxMenux overlay | `systemctl disable --now log2ram.service`, remove config | KEEP the azlux core. The ProxMenux overlay (drop-ins, 6-hour timer override, watcher cron) is NOT VERIFIED here, OPS-17 handoff |
| `proxmenux-fwbr-tune` (+ service, udev rule) | INSTALLED | ProxMenux | GPL-3.0 | `NOT VERIFIED` here | Writes `rp_filter=0`/`log_martians=0` on virtual bridge interfaces at boot and on interface creation | Negligible | — | — | NOT VERIFIED, OPS-17 handoff |
| PBS LXC banner / terminal init | INSTALLED inside the PBS guest | `ct/proxmox-backup-server.sh` installer (historical pin in [pbs-verification.md](pbs-verification.md)) | MIT | Guest exists and runs its PBS service; installer acceptance of PVE 9.3.1 `NOT VERIFIED` | Cosmetic `/etc/motd` text and a terminal-init marker in `/root/.bashrc`; no helper script remains in the guest | None | None | Edit the two files in the guest | OPTIONAL. Cosmetic residue of the installer, not a running helper |
| Disk Health (upstream interactive tool) | ABSENT as a tool; local collector present instead | `tools/pve/disk-health.sh` | MIT | No version gate beyond `pveversion` | See upstream table: apt installs on demand and an optional SMART self-test | Interactive session only | Fully overlaps `smartd`, the local collector and Scrutiny | n/a, nothing installed | REPLACE: keep the native `smartd` plus local/repository collector; do not adopt the interactive tool as the monitor |
| AMD microcode | Script ABSENT; native package present | `tools/pve/microcode.sh` | MIT | Version-agnostic | Downloads a Debian-pool `.deb` and `dpkg -i` it, bypassing apt; needs a reboot to load | One package per run | Overlaps the native `amd64-microcode` package (host: `3.20251202.1`, `VERIFIED`) | Downgrade/reinstall via apt, reboot | REPLACE with native apt updates. The script's manual-download path is weaker than the package the host already tracks |
| CPU scaling governor | ABSENT (no script, no governor cron; current governor `performance` on policy 0, `VERIFIED`) | `tools/pve/scaling-governor.sh` | MIT | Reads sysfs; no PVE gate | Changes the live governor for all CPUs; optional `@reboot` persistence via crontab | `performance` raises power and heat on an already compact host | Overlaps the benchmark and power policy in [host-optimization-audit.md](host-optimization-audit.md) | Write the previous governor back to sysfs | OPTIONAL. Only with an explicit power/thermal decision; not a maintenance default |
| Kernel cleanup | ABSENT as a script; old kernels present | `tools/pve/kernel-clean.sh` | MIT | Pattern-based, excludes the running kernel and meta-packages | `apt-get purge` of old kernels plus `autoremove` and `update-grub`; removes the fallback kernels the host currently retains (three 6.8-series kernels `VERIFIED` installed) | Frees disk; removes boot fallbacks | Overlaps manual package hygiene | Reinstall the purged kernel package | OPTIONAL, gated. Run only under a written keep-one-fallback policy, never as-is against the current kernel set |
| Temperature monitoring | ABSENT (no CS script; no `sensors` binary) | none found | — | — | Would need `lm-sensors` plus sensor configuration | Negligible | Overlaps the repository `disk-health.sh` hwmon snapshot once deployed | Remove the package | OPTIONAL via the repository collector, not via Community Scripts. Upstream absence is `NOT VERIFIED` beyond tree/site search |
| ZRAM | ABSENT | none found | — | — | Would add a compressed block device as swap; interacts with the already-full swap and log2ram's tmpfs choice | RAM set aside; CPU cost under pressure | Overlaps [memory-and-swap-policy.md](memory-and-swap-policy.md) options | Remove the zram unit and swapoff | OPTIONAL, decided by the memory/swap policy, not by a Community Scripts helper |
| ZSWAP | ABSENT as configuration (zswap exists in the kernel with `enabled=N`) | none found | — | Kernel-parameter territory on 7.0.x, `NOT VERIFIED` for this kernel | Kernel command line or sysfs change plus reboot | Pool capped by `max_pool_percent` | Same memory/swap policy overlap as ZRAM | Remove the parameter, reboot | OPTIONAL, same policy gate as ZRAM |
| Storage diagnostics (Scrutiny collector) | ABSENT (no collector binary or timer in the listings) | `tools/pve/scrutiny-collector.sh` | MIT (wrapper); collector binary licence `NOT VERIFIED` | No PVE gate beyond root and `smartctl` | Downloads a release binary, apt-installs `smartmontools` if missing, enables a 15-minute timer, needs an external Scrutiny UI to be decided and reachable | Small periodic collector | Overlaps `smartd`, the local collector, and TrueNAS-side SMART visibility gaps documented in [ata3-monitoring-evidence.md](ata3-monitoring-evidence.md) | Disable the timer/service and remove the binary and config | OPTIONAL. Only if an external Scrutiny UI is adopted deliberately; otherwise the existing collector covers the host disks |
| Security maintenance | ABSENT as a script; `fail2ban` active, Lynis 3.1.8 present without a schedule found, `patchmon-agent` running | `tools/pve/post-pve-install.sh` is the nearest tool | MIT | Supports PVE 9.0-9.3.x per [retention-plan.md](retention-plan.md) | Repository and nag changes, UI package reinstalls, possible reboot; not an ongoing security agent | One-shot | Overlaps native apt/`pve-daily-update` and the running agents | Restore apt sources from backup; reinstall UI packages | REPLACE with the already-present native mechanisms. Do not run `post-pve-install.sh` as maintenance |
| UPS / NUT | ABSENT (`nut-monitor`/`nut-server` inactive; no `pve-ups` container in `pct list`, `VERIFIED`) | `ct/pve-ups.sh` + `install/pve-ups-install.sh` | MIT (wrapper); underlying `pve-ups` licence `NOT VERIFIED` | Container-side tool, Debian 13 target | Creates a privileged-adjacent monitoring container, deploys a Python service with `uv`, enables agent path/timer units; expects UPS hardware and agent hosts | A small dedicated container | Overlaps native NUT, which is not installed; hardware presence is `NOT VERIFIED` | Destroy the container and its services; remove agent units on monitored hosts | OPTIONAL, gated on knowing the UPS hardware exists. Without hardware it solves nothing |

Notes on individual verdicts:

- The only installed Community Scripts artifact whose upstream has moved is
  `update-lxcs.sh`. The installed copy predates the current upstream worker,
  whose diff is material (healthcheck ping support, cache-clean option). The
  `VERDICT` is therefore UPDATE after a reviewed re-pin, with the exclusion
  list filled in first; the current empty exclusion list means the weekly
  job upgrades every guest and restarts stopped ones.
- `pve-remove-nag.sh` is the one installed item that silently disables a
  vendor reminder by editing package-owned files. It does not disable a
  security control, but it does not survive package upgrades and nothing
  re-applies it. That fragility, not the nag itself, drives the REMOVE
  verdict.
- Nothing installed was traced to a Community Scripts script that disables a
  security feature. `fail2ban` is active, `smartd` runs its default
  `DEVICESCAN`, and no Community Scripts security-maintenance script exists
  on the host.
- ProxMenux-owned items (`menu`, monitor service, fwbr tune, log2ram
  overlay) appear above only for attribution. Their keep/remove decision is
  OPS-17, including the GPL-3.0 licence consequence recorded in
  [upstream-research.md](upstream-research.md).

## NOT RUN

| Step | State | Reason |
|---|---|---|
| Executing any helper script on the host | NOT RUN | Read-only audit; scripts were read, hashed and inspected, never run (`head`, `tail`, `grep`, `sha256sum` only) |
| Running `post-pve-install.sh` or any other post-install script | NOT RUN | Changes repositories and UI packages; classified `BLOCKED` in [retention-plan.md](retention-plan.md) |
| Running the upstream `disk-health.sh`, `microcode.sh`, `scaling-governor.sh`, `kernel-clean.sh`, `update-lxcs-cron.sh` or `scrutiny-collector.sh` installers | NOT RUN | Documentation comparison only; several would apt-install packages or purge kernels |
| SMART self-test on any disk | NOT RUN | Offered by the upstream Disk Health tool; not started |
| Governor, zram, zswap or kernel changes | NOT RUN | Proposals only, each needs its own approved unit |
| Updating or excluding containers via `update-lxcs.sh` | NOT RUN | The weekly cron was observed, not triggered |
| Removing the nag patch or any helper | NOT RUN | Verdicts are proposals; removal is a separate approved unit |
| Installing `lm-sensors`, Scrutiny, NUT or `pve-ups` | NOT RUN | Absence recorded; adoption is OPTIONAL and gated above |
| Full restore or backup verification | NOT RUN | Outside this ticket; see [pbs-verification.md](pbs-verification.md) |

Read-only guest inspection inside the PBS container was limited to reading
`/etc/motd` and grepping for the terminal-init marker; no guest file was
changed.

## NOT VERIFIED

- Which upstream revision any installed copy on the host was taken from: the
  host keeps no version stamp for `update-lxcs.sh`, and neither local script
  (`pve-apply-hookscript.sh`, `pve-remove-nag.sh`) carries an upstream header.
- Whether the installed `update-lxcs.sh` matches any historical upstream
  blob exactly; only the current upstream blob was compared by size and pin.
- Full contents and behaviour of the Community Scripts terminal-init block
  in the PBS guest's `/root/.bashrc` (only its marker line was read).
- Absence of ZRAM, ZSWAP and temperature scripts upstream beyond repository
  tree, catalogue-slug and code-search evidence.
- Licence of the underlying projects behind two wrappers: `ffind-dev/pve-ups`
  (behind the UPS container) and the Scrutiny collector binary.
- Whether any UPS hardware exists on this host.
- Whether Lynis or the iptag tool run on any schedule outside the units and
  cron entries observed.
- Explicit PVE 9.3.1 support statements inside the version-agnostic tools
  (microcode, scaling governor, kernel cleanup, Scrutiny collector): none was
  found in the files read, so compatibility there rests on the mechanisms
  they use (`dpkg`, sysfs, `apt`), not on a vendor support claim.
- Package upgrade state at audit time beyond the kernels and microcode
  package read above; the twelve upgradable packages from
  [host-optimization-audit.md](host-optimization-audit.md) were not re-counted.

## Sources

- Host evidence: read-only SSH inventory of `/usr/local/bin`,
  `/usr/local/sbin`, crontab, `/etc/cron.d`, systemd units and timers,
  `dpkg -l`, `pveversion`, collected 2026-12-10.
- Upstream: `community-scripts/ProxmoxVE` at `main` via `gh api`
  (repository metadata, root `LICENSE`, per-path blobs and last-commit pins)
  and <https://community-scripts.org/> script pages.
- `azlux/log2ram` and `MacRimi/ProxMenux` licences read from their root
  `LICENSE` files via `gh api`.
- Local documents: [host-optimization-audit.md](host-optimization-audit.md),
  [pbs-verification.md](pbs-verification.md),
  [retention-plan.md](retention-plan.md),
  [ata3-monitoring-evidence.md](ata3-monitoring-evidence.md),
  [memory-and-swap-policy.md](memory-and-swap-policy.md),
  [upstream-research.md](upstream-research.md).
