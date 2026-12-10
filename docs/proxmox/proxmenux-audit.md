# ProxMenux audit

Read-only audit of every ProxMenux-attributed artifact present on the
`pve.example` host (Proxmox VE 9.3.1, running kernel `7.0.14-30-pve`), plus
the local and azlux items those artifacts sit next to. Status: documentation
only. No ProxMenux script was executed or rerun, the `menu` launcher was not
started, nothing was installed, updated, disabled or removed on the host, and
no host file was written. Rollback commands below are recorded, not executed.

- Reconciles against: [community-scripts-audit.md](community-scripts-audit.md).
  Its verdicts stand and are not contradicted here: the azlux log2ram core is
  KEEP, the repository disk-health collector replaces the host copy in a
  separate unit, and native `smartd` stays the disk monitor. The rows that
  document handed to this audit (`menu`, monitor service, fwbr tune, log2ram
  overlay) are decided below.
- Licence consequence is recorded in [upstream-research.md](upstream-research.md):
  ProxMenux is GPL-3.0, so only ideas may be taken from it. Nothing in this
  repository copies its code.

Evidence labels are `VERIFIED` (read directly on the host or in the upstream
file named), `NOT VERIFIED` (searched for, but not established), and
`PROPOSED` (a verdict or a future action, not an executed change).

Identifiers that would expose the real host (addresses, interface names and
addresses, guest numbers, storage names, database contents) are redacted or
generalised throughout. Monitor databases were opened read-only for table
names only; no row was dumped.

## Upstream identity

`VERIFIED` via `gh api` on 2026-12-10:

| Item | Observed |
|---|---|
| Repository | `MacRimi/ProxMenux`, default branch `main` at `dd1e4c6c9225` (2026-12-10), not archived, pushed 2026-12-10 |
| Licence | GPL-3.0. Read from the root `LICENSE` file (blob `f288702d2fa1`, "GNU GENERAL PUBLIC LICENSE, Version 3, 29 June 2007"), not taken from a README or API claim |
| Latest release | `v1.2.9` published 2026-11-30; tag commit `23f15842ab63`. `version.txt` on `main` reads `1.2.9` |
| Installed-era tag | `v1.2.8` published 2026-11-02; tag commit `8fe9d207d03b` |
| azlux log2ram upstream | `azlux/log2ram`, MIT read from its `LICENSE` file at tag `1.7.2` |

### Installed version evidence

`VERIFIED` on the host:

- `/usr/local/share/proxmenux/version.txt` reads `1.2.8` (6 bytes, git blob
  `db6fb4a91137`, identical to the same path at upstream `v1.2.8`).
- The `menu` header reads "Version 1.2", last updated 18/03/2026, GPL-3.0
  (11151 bytes, SHA-256 `cad885cc12512393...`).
- `/usr/local/share/proxmenux/monitor-app/package.json` names the app
  `ProxMenux-Monitor` at version `1.2.8`.
- No `beta_version.txt` exists in the share tree, and `config.json` has no
  `beta_program` key, so the launcher's beta branch (see below) is inactive.
  Config keys observed, values not recorded: `language`, `jq`, `dialog`,
  `curl`, `git`, `proxmenux_monitor`, `update_available`.
- Upstream is one release ahead: latest tag `v1.2.9` against installed
  `1.2.8`, with `main` further ahead again. The install is nevertheless not a
  clean `v1.2.8` snapshot; see the pin table.

### Per-file pins

Installed git blob ids were computed on the host (git-style SHA-1 over the
file bytes) and compared with `gh api .../contents/<path>?ref=` at `main`,
`v1.2.8` and `v1.2.9`. "Last commit" is the last commit touching the path on
`main`. A blob match proves byte identity with that upstream revision; it
does not prove how the file got onto the host.

| Installed path | Installed blob | Upstream path | Blob at `main` / `v1.2.8` | Last commit on `main` | Match |
|---|---|---|---|---|---|
| `/usr/local/bin/menu` | `a04a0645a742` | `menu` | `c7e247208e4c` / `a04a0645a742` | `65f92d918dcd` 2026-11-21 | byte-identical to `v1.2.8` |
| `/usr/local/share/proxmenux/install_proxmenux.sh` | `8e7b12f99f57` | `install_proxmenux.sh` | `333a405196d7` / `8e7b12f99f57` | `dfe1d27d69bb` 2026-11-30 | byte-identical to `v1.2.8` |
| `/usr/local/share/proxmenux/utils.sh` | `1deb1dd60668` | `scripts/utils.sh` | `8512730e4927` / `1deb1dd60668` | `5434ae1d3edd` 2026-11-15 | byte-identical to `v1.2.8` |
| `/usr/local/share/proxmenux/version.txt` | `db6fb4a91137` | `version.txt` | `9d4f8239dc9c` / `db6fb4a91137` | `24398fdf1e1a` 2026-11-30 | byte-identical to `v1.2.8` |
| `/usr/local/share/proxmenux/scripts/global/log2ram_watch.sh` | `45b889db8919` | same path | `45b889db8919` / `45b889db8919` | `4cefc0484b91` 2026-10-27 | identical at both refs |
| `/usr/local/share/proxmenux/scripts/global/log2ram_keep_on_disk.sh` | `3e183e7498ac` | same path | `3e183e7498ac` / `bbffe24393b3` | `6a1513a0143d` 2026-11-02 | identical to `main`/`v1.2.9`, differs from `v1.2.8` |
| `/usr/local/share/proxmenux/scripts/global/log2ram_setup.sh` | `fdb7a4854184` | same path | `fdb7a4854184` / `02f5abff1114` | `6a1513a0143d` 2026-11-02 | identical to `main`/`v1.2.9`, differs from `v1.2.8` |
| `/usr/local/share/proxmenux/scripts/post_install/auto_post_install.sh` | `1891d724aed6` | same path | `1891d724aed6` / `2dbc499258ec` | `6a1513a0143d` 2026-11-02 | identical to `main`/`v1.2.9`, differs from `v1.2.8` (same size) |
| `/usr/local/share/proxmenux/scripts/post_install/customizable_post_install.sh` | `2d496ff70f87` | same path | `d17c7987240c` / `d351265942dc` | `e9437227d71a` 2026-11-08 | `NOT VERIFIED`: installed size 141538 matches `v1.2.8` size, blob matches neither ref |
| `/usr/local/share/proxmenux/scripts/post_install/uninstall-tools.sh` | `498fc02ce6fe` | same path | `498fc02ce6fe` / `498fc02ce6fe` | `4cefc0484b91` 2026-10-27 | identical at both refs |
| `/usr/local/share/proxmenux/scripts/security/fail2ban_installer.sh` | `4d82201081c4` | same path | `4d82201081c4` / `4d82201081c4` | `da8a480eff3a` 2026-09-08 | identical at both refs |
| `/usr/local/share/proxmenux/scripts/global/utils-install-functions.sh` | `c4a79559b08f` | same path | `c4a79559b08f` / `c4a79559b08f` | `4cefc0484b91` 2026-10-27 | identical at both refs |
| `/usr/local/share/proxmenux/monitor-app/AppRun` | `74ad4d225827` | `AppImage/scripts/AppRun` | `f106da4a11bf` / `74ad4d225827` | `791230c70970` 2026-11-22 | byte-identical to `v1.2.8` |
| `/usr/local/share/proxmenux/monitor-app/usr/bin/flask_server.py` | `3fea17d185f3` | `AppImage/scripts/flask_server.py` | `d7e0b9945010` / `de42aa2a577f` | `251fa4365ef3` 2026-11-26 | `NOT VERIFIED`: blob matches neither ref (installed 1068168 bytes) |

Generated files (the fwbr helper, its unit and udev rule, the sysctl files,
the log2ram drop-ins, the watcher cron) have no upstream path of their own:
the installed `auto_post_install.sh` and `log2ram_setup.sh` write them from
heredocs, and the installed bodies match those heredocs (`VERIFIED` by
reading both). The monitor unit is written by `install_proxmenux.sh` from a
temp-dir template; no upstream path for it was found in the tree search, so
its upstream source is `NOT VERIFIED`. Its installed body is `VERIFIED` on
the host.

The azlux core is pinned by the ProxMenux setup script itself:
`log2ram_setup.sh` names tag `1.7.2` and commit
`f171449530f8984374c8f69fff3c92af813a694b`, and that commit was confirmed
against `azlux/log2ram` via `gh api`. The installed `/usr/local/bin/log2ram`
blob `e141c641a18c` (5176 bytes) is byte-identical to upstream `log2ram` at
`1.7.2`; the installed service, timer and daily-service sizes (579, 137 and
133 bytes) match the upstream files at that tag.

## Host inventory

`VERIFIED` read-only over SSH (`ls`, `sha256sum`, `head`/`grep`, `systemctl
cat/show/is-enabled/is-active`, `find`, `du`, read-only SQLite schema reads,
live `/proc/sys` reads). Nothing was executed from the ProxMenux tree. Sizes
are bytes, dates are host mtimes, hashes show the first 16 hex digits.

### Launcher and share tree

| Path | Size | Modified | SHA-256 (first 16) | Identity |
|---|---:|---|---|---|
| `/usr/local/bin/menu` | 11151 | 2026-11-24 | `cad885cc12512393` | ProxMenux launcher, header Version 1.2, GPL-3.0. On launch it sources `utils.sh`, checks for updates over HTTPS (stable channel here; the beta channel needs a `beta_program` config key that is absent), optionally self-repairs the monitor unit if its exact broken fingerprint is present, then execs `scripts/menus/main_menu.sh`. A stable update is prompted with a default-no and runs the downloaded installer with `--update`; from inside the monitor terminal it only prints the command instead |
| `/usr/local/share/proxmenux` (whole tree) | 201M on disk | - | - | Root-owned. `monitor-app` 151M, `oci` 22M, `lang` about 6.6M, `scripts` 3.2M with 140 files across backup/restore, global, gpu/tpu, guest, menu, oci, post-install, security, share, storage and utility groups, plus state files and databases below |
| `/usr/local/share/proxmenux/install_proxmenux.sh` | 37116 | 2026-11-24 | `76cf7d17369b45` | Installer and updater. Stops and restarts the monitor service during updates, writes the monitor unit from a temp template, enables and starts the service |
| `/usr/local/share/proxmenux/utils.sh` | 20494 | 2026-11-24 | `1254992fdb173a` | Shared functions sourced by the launcher and menus (translation, package helpers, file writes) |
| `/usr/local/share/proxmenux/managed_installs.json` | 136820 | 2026-12-10 | not hashed | Monitor-side registry of managed installs (top-level keys only were read; contents not recorded) |
| `/usr/local/share/proxmenux/installed_tools.json` | 1111 | 2026-11-25 | not hashed | Post-install tool registry: twelve tools recorded installed by the auto/customizable post-install paths (subscription banner, APT IPv4, APT languages, system limits, memory settings, kernel panic, network optimization, custom bashrc, log2ram, logrotate, persistent network, Proxmox repos) |
| `/usr/local/share/proxmenux/changes/` | 208K | - | - | Content-addressed change journal (objects plus spool), mode 0700. A stored object is byte-identical to the installed fwbr helper, which is how the journal ties to the tuning below |
| `/usr/local/share/proxmenux/logs/lxc-updates/` | 32K | - | - | Scheduled guest-update logs; file names carry guest identifiers and were not recorded or read |
| `/usr/local/share/proxmenux/smart/config/` | empty dir | 2026-09-05 | - | Empty config directory in the share tree |
| `/opt/googletrans-env` | absent | - | - | Environment path named in the launcher header is not present on this host (`VERIFIED` absent) |

### Monitor service and databases

| Item | Observed |
|---|---|
| Unit | `/etc/systemd/system/proxmenux-monitor.service` (322 bytes), enabled and active since 2026-11-25, `Type=simple`, `User=root`, `ExecStart` the extracted `monitor-app/AppRun`, `WorkingDirectory` the share tree, `PORT=8008`, `Restart=on-failure`, `RestartSec=10`, no restart limit in the unit |
| Process | Main PID runs `flask_server.py` under the host Python, plus a `journalctl -f` follower child reading a cursor file in the share tree. `NRestarts=0`. Memory current about 150 MiB at audit time, memory peak about 1.6 GiB, CPU time about 47.6 h since activation (`VERIFIED` via `systemctl show`) |
| Listener | `ss` shows the monitor PID listening on the wildcard address at port 8008 (`VERIFIED`). The server code binds the IPv6 wildcard at the same port, tries an SSL context first and falls back to plain HTTP. A loopback probe returned HTTP 200 and HTTPS connection failure, and no monitor SSL config exists under `/etc/proxmenux`, so at audit time the dashboard was served over plain HTTP on all interfaces (`VERIFIED` for the probe; historical exposure `NOT VERIFIED`) |
| Capabilities in code | Auth/JWT middleware, a web terminal over WebSocket, a script runner, guest/app lifecycle, VM backup and host-update routes, notifications, and bundled `sensors`, `ipmitool` and NUT client binaries inside the AppImage tree (`VERIFIED` from file names and route imports; no route was called) |
| Databases (mode 0600, root) | `monitor.db` 11042816 bytes with tables `disk_temperature_history`, `latency_history`, `temperature_history`; `health_monitor.db` 7987200 bytes with tables `digest_pending`, `disk_observations`, `disk_registry`, `errors`, `events`, `excluded_disks`, `excluded_interfaces`, `excluded_storages`, `notification_delivery_claims`, `notification_history`, `notification_last_sent`, `quiet_pending`, `system_capabilities`, `user_settings`, `webhook_replay_cache`; `audit.db` 45056 bytes with tables `audit_exception_events`, `audit_exceptions`, `audit_findings`, `audit_runs`. Table names only (`VERIFIED`); no rows were read or recorded |

The monitor therefore duplicates three native/repository mechanisms at once:
the Proxmox web interface (a second dashboard on another port), `smartd`
(disk registry, observations and temperature history in its own databases),
and the repository disk-health collector (daily SMART snapshots). That
overlap is a verdict input below, not a finding that the monitor is broken:
it is enabled, active and has not restarted since activation.

### Bridge tuning (fwbr)

| Path | Size | Modified | SHA-256 (first 16) | Identity |
|---|---:|---|---|---|
| `/usr/local/sbin/proxmenux-fwbr-tune` | 857 | 2026-11-25 | `fb5b7f31e75b30f` | Bash helper. With an interface argument it tunes only that interface; without, it sweeps every entry under `/proc/sys/net/ipv4/conf/`. For `fwbr*`, `fwln*`, `fwpr*` and `tap*` names it writes `rp_filter=0` and `log_martians=0`. Written by the network-optimization function in both post-install scripts (`VERIFIED` in the installed heredocs) |
| `/etc/systemd/system/proxmenux-fwbr-tune.service` | enabled, active | 2026-11-25 | - | `Type=oneshot`, `RemainAfterExit=yes`, `After/Wants=network-online.target`, runs the helper with no argument at boot |
| `/etc/udev/rules.d/99-zz-proxmenux-fwbr-tune.rules` | 384 | 2026-11-25 | `36f7caca7ab4fe1d` | One `RUN+="... %k"` rule per prefix (`fwbr*`, `fwln*`, `fwpr*`, `tap*`) on net-device add. The installer removes the older `99-proxmenux-fwbr-tune.rules` name before writing this one |

Live check at audit time (`VERIFIED`): both matching `tap*` interfaces
present carried `rp_filter=2`, not the intended `0`, while
`net.ipv4.conf.all.rp_filter=2` and `log_martians=0` were live from the
sysctl file below. Why the per-interface value is `2` (udev racing interface
creation, a later rewrite, or the loose-mode fallback showing through) is
`NOT VERIFIED`. The helper fails silently by construction: it sets only
`set -u`, guards each write with a writability test, and the installer
ignores its exit status.

### sysctl files

`VERIFIED` from file bodies, headers, mtimes and the writing functions in
the installed post-install scripts. All are applied at boot by the standard
sysctl.d mechanism in filename order.

| File | Modified | Owner evidence | Contents (live values match) |
|---|---|---|---|
| `/etc/sysctl.d/99-proxmenux-ip-forward.conf` | 2026-09-05 | ProxMenux by name (57 bytes, SHA-256 `cf5bdce2ce87b5`). No writing code for this file was found anywhere in the installed tree or installer (`NOT VERIFIED` origin) | `net.ipv4.ip_forward=1`, `net.ipv6.conf.all.forwarding=1` |
| `/etc/sysctl.d/99-network.conf` | 2026-11-25 | ProxMenux network optimization (`VERIFIED` heredoc, tool `network_optimization` in the registry) | Buffer and queue sizes, `somaxconn=8192`, redirect and source-route acceptance off, `log_martians=0` on all/default, `rp_filter=2` (loose) on all/default, two ICMP hardening switches, local port range, TCP window scaling/MTU probing settings, unix datagram queue |
| `/etc/sysctl.d/99-fs.conf` | 2026-09-05 | Header "ProxMenux configuration"; system-limits function (`VERIFIED`) | `fs.nr_open` and `fs.file-max` 2097152, `fs.aio-max-nr` 1048576 |
| `/etc/sysctl.d/99-maxkeys.conf` | 2026-09-05 | Same function (`VERIFIED`) | `kernel.keys` root and user maxima 1000000 |
| `/etc/sysctl.d/99-maxwatches.conf` | 2026-09-05 | Same function (`VERIFIED`) | inotify watches, instances and queued events 1048576 |
| `/etc/sysctl.d/99-swap.conf` | 2026-09-05 | Same function (`VERIFIED`) | `vm.swappiness=10`, `vm.vfs_cache_pressure=100` |
| `/etc/sysctl.d/99-memory.conf` | 2026-09-05 | Memory-settings function (`VERIFIED`) | `vm.swappiness=10` (duplicate of `99-swap.conf`), dirty ratios 15/5, `vm.max_map_count=262144`, `vm.compaction_proactiveness=20` |
| `/etc/sysctl.d/99-kernelpanic.conf` | 2026-09-05 | Kernel-panic function (`VERIFIED`) | `kernel.core_pattern` under `/var/crash`, `kernel.panic=10`, `kernel.panic_on_oops=1`, `kernel.hardlockup_panic=1` |

The same system-limits function also wrote `/etc/security/limits.d/99-limits.conf`
(present, 318 bytes: wildcard and root `nproc`/`nofile` limits), PAM
`pam_limits` session lines (present in both PAM files checked) and a
`ulimit -n` line in the root profile (present). Its systemd
`DefaultLimitNOFILE` appends were `NOT VERIFIED` on this host: only the
commented distribution defaults were found.

Forwarding duplication (`VERIFIED`): `/etc/sysctl.d/99-custom.conf` already
carries active `net.ipv4.ip_forward=1` and IPv6 forwarding lines with the
same values. Removing the ProxMenux-named file alone would not disable
forwarding; the setting has a second, earlier source.

### log2ram core and ProxMenux overlay

| Item | Owner | Observed (`VERIFIED`) |
|---|---|---|
| `/usr/local/bin/log2ram` (5176 bytes), `/etc/log2ram.conf`, `log2ram.service`, `log2ram-daily.service`, `log2ram-daily.timer`, `/etc/logrotate.d/log2ram` | azlux log2ram core, MIT | Installed by the ProxMenux setup script from its pinned `1.7.2` checkout without running azlux's own installer. Config: `SIZE=512M`, `ZL2R=false` (plain tmpfs), `PATH_DISK="/var/log"`, `JOURNALD_AWARE=false`, notifications off. `/var/log` is a 512M tmpfs at audit time (3% used); the disk copy lives under the sibling `hdd.` directory. Service and timer enabled and active |
| `/etc/systemd/system/log2ram.service.d/proxmenux.conf` drop-in | ProxMenux overlay | Adds `ExecStartPre` running `log2ram_keep_on_disk.sh` before log2ram mounts `/var/log` in RAM, clears and re-adds `ExecReload` as log2ram `write` plus a forced `sync` of the disk copy |
| `/etc/systemd/system/log2ram-daily.timer.d/proxmenux.conf` drop-in | ProxMenux overlay | Clears the upstream daily calendar and syncs every 6 hours at minute 55 (`VERIFIED` in the live timer) |
| `/usr/local/share/proxmenux/scripts/global/log2ram_keep_on_disk.sh` | ProxMenux overlay | Before the RAM mount, moves the journal, PVE task-log and PBS log folders to disk-side `hdd.` siblings and replaces them with symlinks, so those records survive a power cut and never enter RAM. With its revert environment set it puts the folders back; on success it flips `JOURNALD_AWARE` off in the azlux config. Live state matches: the journal and PVE log folders are symlinks to their disk siblings (`VERIFIED`) |
| `/etc/systemd/journald.conf.d/proxmenux-log2ram.conf` | ProxMenux overlay | `Storage=persistent`, `SystemMaxUse=1G`, `SystemKeepFree=256M`, `MaxLevelStore=info` (comment ties the last to monitor log display and fail2ban detection) |
| `/etc/tmpfiles.d/journal-nocow.conf` | ProxMenux overlay | Marks the disk-side journal tree no-copy-on-write (for copy-on-write filesystems) |
| `/etc/cron.d/log2ram-auto-sync` | ProxMenux overlay | Every ten minutes at minutes 3-59/10, user root, niced and ioniced: runs `log2ram_watch.sh` (294 bytes, SHA-256 `fdd4d713aad769fb`). The watcher exits 0 unless `/var/log` is the tmpfs mount and at least 85% full; then, under a non-blocking `flock`, it force-rotates logs, gzips fresh rotations and reloads log2ram. All failures are swallowed with `|| true` |
| `proxmenux-log2ram-revert.service` | ProxMenux overlay, absent | The setup script defines this one-shot revert unit for the uninstall path, but the unit file is not present and the unit is not loaded (`VERIFIED` absent). Reverting the keep-on-disk relocation without the script's own uninstall flow is therefore a manual sequence, recorded in the matrix |
| `/etc/logrotate.d/proxmox-backup-api` | ProxMenux template, absent here | The setup script can write a size-based rotation rule for PBS API logs; the file is absent on this host (`VERIFIED` absent; PBS runs as a guest here, so the PBS log folder on the host does not exist either) |

### Local SATA fix (not ProxMenux)

| Path | Observed (`VERIFIED`) |
|---|---|
| `/etc/systemd/system/sata-lpm-max.service` | Local oneshot unit (561 bytes), enabled and active. Its documentation line points at a hardware-vendor notes repository, and its comment records that the kernel controller option is ignored for the affected ports. It writes `max_performance` to every host `link_power_management_policy` sysfs file with errors ignored. All four host values read back `max_performance` |
| `/etc/udev/rules.d/99-sata-lpm-max-performance.rules` | Scoped to the single affected AHCI controller (address not recorded) and matching process name; sets the same policy on device add/change. Its comment ties the rule to transport errors seen with link power management enabled on that controller |

Neither file carries a ProxMenux name, header or reference, and the writing
code is not in the ProxMenux tree. Owner: local.

### fail2ban, network names and state directories

| Item | Observed (`VERIFIED`) |
|---|---|
| `/etc/fail2ban/filter.d/proxmenux.conf` and `/etc/fail2ban/jail.d/proxmenux.conf` | ProxMenux monitor jail: watches `/var/log/proxmenux-auth.log` (present, 201 bytes), ports 8008/http/https, `maxretry=3`, `bantime=3600`, `findtime=600`. `fail2ban-client status` confirms the jail loaded (one historical failure, none banned at audit time). fail2ban itself is enabled and active and is not a ProxMenux component |
| `/etc/fail2ban/jail.d/99-proxmenux-ignore.local` | Header says it is managed by the monitor's security page. It ignores loopback plus one LAN address (value redacted) and itself |
| sshd hardening in `fail2ban_installer.sh` | The installer can set `MaxAuthTries 3` and backs up the previous value to `sshd_maxauthtries_backup` in the share tree (2 bytes present). No active `MaxAuthTries` line exists in the live sshd config (only the commented distribution default), so that hardening is not in effect at audit time (`VERIFIED`); whether it was ever applied and reverted is `NOT VERIFIED` |
| `/etc/systemd/network/10-proxmenux-<adapter>.link` (two files) | Pin the two physical adapter names by link-layer address (values redacted), excluding bridges. Written by the persistent-network code in `utils-install-functions.sh` (`VERIFIED`). Both pinned names are referenced in `/etc/network/interfaces`, so the names are load-bearing for the current config |
| `/etc/proxmenux/apps/` | Mode 0700 directory holding one per-guest JSON file (file name redacted; contents not read). No SSL config file sits beside it |
| `/var/lib/proxmenux/` | Monitor state: `helpers_cache.json` and `app_tracking_hints.json` (428K total) plus an empty `backup-jobs` directory |

A `find` across `/etc`, `/usr/local`, `/var/lib` and `/opt` for
`proxmenux`, `log2ram` and `sata-lpm` names (`VERIFIED`) found no other
ProxMenux-named unit, cron entry, sysctl file or path beyond the tables
above and symlink targets under `.wants` directories. The zram-generator
config the post-install scripts can write
(`/etc/systemd/zram-generator.conf.d/90-proxmenux.conf`) is absent, and no
zram device exists, consistent with the community-scripts audit.

## Attribution and verdicts

Installed state: `INSTALLED` (present as found), `VARIANT` (present but not
identical to the named upstream ref), or `NOT VERIFIED`. Verdicts are
`PROPOSED`; applying any of them is a separate approved unit, in dependency
order. Rollback commands are the exact commands a future approved unit
would run; none was executed here.

| Item | Installed state | Owner / source | Licence | What it does, schedule, persistent mods | Overhead | Overlap | Rollback (not executed) | Verdict |
|---|---|---|---|---|---|---|---|---|
| `menu` launcher plus share-tree scripts, `utils.sh`, language files and OCI engine | INSTALLED; core blobs byte-identical to `v1.2.8`, some post-install files byte-identical to later `main` | ProxMenux upstream | GPL-3.0 | Interactive root menu only; no schedule found. Launch side effects: update check over HTTPS with a default-no prompt (then runs the downloaded installer), monitor-unit auto-repair when its exact fingerprint matches, translation/cache initialisation in the share tree. Accompanying writes are the post-install items below | Interactive only; 201M tree on disk | Native PVE CLI/UI and the Community Scripts helpers already cover guest lifecycle; `main_menu.sh` also reaches the post-install and security installers | Remove `/usr/local/bin/menu` and the share tree after the monitor is dealt with (see ordering note) | OPTIONAL. Keep only as a deliberate on-duty tool pinned to a tag (update path exists to `v1.2.9`, one release ahead, `VERIFIED`); it is not needed by anything unattended. If kept and updated, do it as its own reviewed unit, never from the monitor terminal (the launcher itself warns about that) |
| `proxmenux-monitor.service` plus `monitor-app`, its three databases and `/var/lib/proxmenux` | INSTALLED and active; `flask_server.py` blob `NOT VERIFIED` against both refs | ProxMenux upstream (unit templated by its installer; upstream path `NOT VERIFIED`) | GPL-3.0 | Unattended root web dashboard, enabled at boot, `Restart=on-failure` every 10s with no limit. Persistent mods: listens on the wildcard address at port 8008 over plain HTTP at audit time, writes three root-only databases, follows the journal, and its security page manages the fail2ban ignore list. Failure behaviour: restarts forever on failure; the launcher can rewrite its unit at next menu launch if the old bare-AppImage fingerprint reappears | About 150 MiB current memory (1.6 GiB peak), about 47.6 h CPU since activation, 19M of live databases, 151M tree | Fully overlaps the native PVE web interface, native notifications, `smartd` (disk registry/observations/temperatures), and the repository disk-health collector. The community-scripts audit keeps `smartd` plus the collector as the disk monitor; this service is a third, heavier copy of that ground | `systemctl disable --now proxmenux-monitor.service`; `rm /etc/systemd/system/proxmenux-monitor.service`; `systemctl daemon-reload` | REMOVE (proposed). Largest unattended third-party surface on the hypervisor: root process, wildcard listener, plain HTTP at audit time, terminal and script-runner routes in code, and a server blob that matches no upstream ref. Nothing native depends on it. Gate: confirm no operator workflow needs the dashboard first |
| `proxmenux-fwbr-tune` helper, service and udev rule | INSTALLED and enabled; live per-interface value contradicts the intended one (`NOT VERIFIED` cause) | ProxMenux post-install heredoc | GPL-3.0 | Writes `rp_filter=0` and `log_martians=0` on virtual bridge/tap interfaces at boot and on interface creation. Persistent for the life of each interface; silent on every failure path | Negligible | Native PVE bridge/firewall handling plus the global `rp_filter=2` in `99-network.conf`. Disabling reverse-path filtering entirely (0) is weaker than the loose mode (2) already configured globally | `systemctl disable --now proxmenux-fwbr-tune.service`; `rm /etc/systemd/system/proxmenux-fwbr-tune.service /usr/local/sbin/proxmenux-fwbr-tune /etc/udev/rules.d/99-zz-proxmenux-fwbr-tune.rules`; `udevadm control --reload-rules`; `systemctl daemon-reload` (live values revert per interface on reboot or recreation) | REMOVE (proposed). Intended value weakens spoof protection beyond the configured loose mode, and at audit time it was not even taking effect on the interfaces present. If asymmetric routing through firewall bridges is ever shown to need it, re-add deliberately as a local file under the network policy, not via the menu |
| `/etc/sysctl.d/99-proxmenux-ip-forward.conf` | INSTALLED; origin script `NOT VERIFIED` | ProxMenux by name only | GPL-3.0 (assumed by name; no header in file) | Sets IPv4 and IPv6 forwarding on at boot. Live values verified 1/1 | None | Duplicate of the active forwarding lines in `99-custom.conf` (same values, earlier file); forwarding itself is required native PVE behaviour for guest networking | `rm /etc/sysctl.d/99-proxmenux-ip-forward.conf` (does not disable forwarding while the duplicate remains; `sysctl --system` reapplies the rest) | REMOVE the file, KEEP the setting. Smallest change that drops the unattributed file without touching guest networking |
| `/etc/sysctl.d/99-network.conf` | INSTALLED, values live | ProxMenux network optimization | GPL-3.0 | Boot-time network tuning: core buffers, redirect/source-route acceptance off, martian logging off, loose `rp_filter=2`, ICMP and TCP socket tuning | None at runtime; larger socket buffers on demand | Overlaps distribution sysctl defaults and the fwbr helper above (which contradicts its `rp_filter` value per-interface by design) | `rm /etc/sysctl.d/99-network.conf`; `sysctl --system` (or reboot) to drop the values | OPTIONAL. No line was found harmful at audit time, but each value is a policy choice (notably martian logging off and loose reverse-path filtering). Keep only under an explicit network-policy decision; do not let a menu re-apply it silently |
| Other ProxMenux sysctl files: `99-fs.conf`, `99-maxkeys.conf`, `99-maxwatches.conf`, `99-swap.conf`, `99-memory.conf`, `99-kernelpanic.conf`, plus `/etc/security/limits.d/99-limits.conf` | INSTALLED | ProxMenux system-limits, memory-settings and kernel-panic functions | GPL-3.0 | Boot-time limits and VM tuning. Persistent mods beyond sysctl: PAM limits lines and a root-profile `ulimit` (present); systemd `DefaultLimitNOFILE` appends `NOT VERIFIED`. Kernel-panic file makes the host auto-reboot 10s after a panic/oops/hardlockup and write crash cores. Failure behaviour: a bad file would only warn in the boot journal | None measurable; doubled `vm.swappiness=10` in two files | `99-memory.conf` duplicates `99-swap.conf` on swappiness; memory values sit under [memory-and-swap-policy.md](memory-and-swap-policy.md), which takes swappiness 10 as the current option-A baseline and must own any change | Remove the single file under review, then `sysctl --system` (limits/PAM/profile lines removed separately; kernel-panic values revert on reboot) | OPTIONAL, per file, under their owning policies. The limits set is plausible for a VM host; the panic-reboot file is a deliberate headless-host choice that hides the panic it recovers from. Neither needs the menu to persist |
| azlux log2ram core: binary, units, config, logrotate rule | INSTALLED; binary byte-identical to upstream `1.7.2` | azlux/log2ram core, installed by the ProxMenux setup script from its pinned checkout (its own installer not run) | MIT | `/var/log` on a 512M tmpfs, synced to disk by the timer below. Persistent risk (documented upstream behaviour): unsynced logs are lost on power failure | 512M RAM reserved; measured 3% used at audit time | Overlaps plain journald-on-disk practice; the overlay below exists to mitigate exactly this | `systemctl disable --now log2ram.service log2ram-daily.timer` only as part of the overlay unwind below; then remove the azlux files | KEEP. Agrees with [community-scripts-audit.md](community-scripts-audit.md). Verified pin, small surface, and the tmpfs cost is measured, not assumed |
| ProxMenux log2ram overlay: service and timer drop-ins, keep-on-disk helper, journald drop-in, tmpfiles rule | INSTALLED and live (journal and PVE task logs are disk symlinks) | ProxMenux `log2ram_setup.sh` | GPL-3.0 | Schedule: keep-on-disk runs before every log2ram start; sync moves from daily to every 6 hours. Persistent mods: folder relocation with symlinks, journald storage/max-use limits, no-copy-on-write tmpfiles. Failure behaviour: if the keep-on-disk helper fails at boot, its non-zero exit fails the log2ram unit start (it only flips `JOURNALD_AWARE` off after a fully successful relocation) | Negligible CPU; journal now bounded at 1G on disk | Overlaps journald defaults; it is the mitigation that makes the kept core above acceptable on a host whose task logs must survive power loss | Sequence, not executed: run the helper with its revert setting at a boot where log2ram is disabled so the folders move back, remove both drop-ins, the journald drop-in and the tmpfiles rule, `systemctl daemon-reload`, restart journald, then put `JOURNALD_AWARE` back only if the core stays | OPTIONAL, and only together with the core. The keep-on-disk relocation is the one overlay piece with a clear safety payoff; the 6-hour timer and journald caps are policy choices to re-take locally if the overlay goes. Never remove the core and leave the symlinks behind |
| `/etc/cron.d/log2ram-auto-sync` watcher | INSTALLED | ProxMenux overlay | GPL-3.0 | Every ten minutes, niced/ioniced; acts only at 85% tmpfs fill (3% at audit time), then force-rotates, compresses and syncs under a lock; every failure swallowed | Negligible unless triggered | Redundant safety valve over the 6-hour timer; overlaps logrotate itself | `rm /etc/cron.d/log2ram-auto-sync` | OPTIONAL. Cheap and inert at current fill, but not load-bearing while the timer syncs every 6 hours. Remove with the overlay, or keep deliberately as the tmpfs-full safety valve |
| `sata-lpm-max.service` plus its udev rule | INSTALLED, enabled, active; all host policies read back `max_performance` | Local (hardware-vendor notes referenced in the unit; not ProxMenux) | local, no licence header in the unit | Writes `max_performance` to every SATA link-power sysfs file at boot, and to the one affected controller on device add/change. Failures ignored by construction (`|| true` in the loop) | Negligible; trades link power saving for link stability | No native PVE equivalent; the kernel controller option is documented in the unit as ignored for these ports | `systemctl disable --now sata-lpm-max.service`; `rm /etc/systemd/system/sata-lpm-max.service /etc/udev/rules.d/99-sata-lpm-max-performance.rules`; `udevadm control --reload-rules`; `systemctl daemon-reload` (policy itself resets on reboot) | KEEP as a local fix. It is outside the ProxMenux surface and its effect is verified live; removing it re-opens the link-error behaviour its comments record |
| fail2ban ProxMenux jail, filter and managed ignore list | INSTALLED; jail loaded in the running fail2ban | ProxMenux security installer and monitor security page; fail2ban itself is a distribution package | GPL-3.0 (ProxMenux files); fail2ban GPL-2.0 | Watches the monitor auth log on port 8008, bans after 3 failures (3600s). The managed ignore list pins loopback plus one LAN address into every jail. The companion `MaxAuthTries` sshd hardening is not in effect (see inventory) | One small jail in a running service | Overlaps the native fail2ban installation; its only log source is the monitor above | `rm /etc/fail2ban/filter.d/proxmenux.conf /etc/fail2ban/jail.d/proxmenux.conf /etc/fail2ban/jail.d/99-proxmenux-ignore.local`; `systemctl reload fail2ban` (ignore-list change then needs the surviving jails reviewed) | OPTIONAL, tied to the monitor verdict: REMOVE with the monitor, since its log source and managed ignore list go with it. KEEP fail2ban itself (native, active) |
| Persistent adapter `.link` files (two, names redacted) | INSTALLED; both pinned names referenced by the network config | ProxMenux persistent-network code | GPL-3.0 | Pin physical adapter names by link-layer address at boot, bridges excluded. Persistent until files are removed; a NIC swap silently stops matching | None | Overlaps predictable interface naming; removing them risks a boot-time rename against the saved network config | `rm /etc/systemd/network/10-proxmenux-*.link` only together with a reviewed rename in the network config and a reboot | OPTIONAL, keep while the saved config uses those names. Revisit only on a NIC change, as its own unit |
| `/etc/proxmenux/apps/` day-state and `/var/lib/proxmenux/` monitor state | INSTALLED | ProxMenux menu/monitor state | GPL-3.0 | Written by the menu/monitor at runtime (per-guest app file, helper caches, backup-job state). No schedule of their own | 440K combined | None native | Remove with their owning components (`systemctl disable --now proxmenux-monitor.service` first for `/var/lib/proxmenux`; the `/etc/proxmenux` apps file goes with the share tree) | REMOVE with the monitor/share-tree units they belong to; no independent value |
| Other post-install writes proven in the installed scripts: APT IPv4 forcing, PAM limits lines, root-profile `ulimit`, interfaces-source include, banner/APT-language/repository tools in the registry | INSTALLED (files and lines present as inventoried) | ProxMenux post-install functions | GPL-3.0 | One-shot writes at install time, no schedules. `99-force-ipv4` forces APT onto IPv4 (27 bytes, present); the interfaces file gained a `source` include for drop-in snippets (present) | None | Overlaps distribution defaults; the registry lists twelve applied tools but only the files above were individually verified | Per file under its owning policy (example shape: `rm /etc/apt/apt.conf.d/99-force-ipv4`); never via a blanket registry reset | OPTIONAL per file. Recorded here so the footprint is complete; none of them justifies keeping the menu or monitor by itself |

Ordering note for any future approved removal unit: disable the monitor
before touching the share tree, and remove the watcher cron and overlay
drop-ins in the same unit that removes or keeps the log2ram core, so no
half-relocated log folders survive a reboot. The launcher's auto-repair
only rewrites an existing monitor unit with the exact old fingerprint; a
removed unit stays removed.

### Smallest supported set

`PROPOSED`, consistent with [community-scripts-audit.md](community-scripts-audit.md):

1. Native PVE interface and CLI for guest and host operations; `smartd`
   active with its default scan, and the repository disk-health collector
   (its UPDATE verdict is a separate unit, not this one).
2. azlux log2ram core at its verified `1.7.2` pin, with the keep-on-disk
   relocation re-taken as a local, reviewed unit if the ProxMenux overlay
   is removed; or the overlay kept deliberately while the core stays.
3. The local `sata-lpm-max` service and udev rule (not ProxMenux).
4. Forwarding enabled as native host behaviour, sourced from the existing
   non-ProxMenux sysctl file; the ProxMenux-named duplicate file removed.
5. fail2ban kept without the ProxMenux jail once the monitor is gone.
6. The menu only if an operator actively wants it, pinned to a tag and
   updated by reviewed units; the monitor service and fwbr tuning removed.

## NOT RUN

| Step | State | Reason |
|---|---|---|
| Executing or rerunning any ProxMenux script, the `menu` launcher, the installer, or the monitor AppImage | NOT RUN | Read-only audit; files were read, hashed and grepped only. One loopback HTTP probe of the already-running monitor was made to establish the served scheme; no monitor route beyond `/` was called |
| Disabling, stopping or removing any service, unit, cron entry, sysctl file or udev rule | NOT RUN | Rollbacks are recorded proposals; removal is a separate approved unit |
| Updating ProxMenux to `v1.2.9` or any other revision | NOT RUN | Version gap recorded from `version.txt` evidence and upstream tags only |
| Applying or removing any sysctl value live | NOT RUN | Live values were read from `/proc/sys`; nothing was written |
| Triggering the log2ram watcher, a log2ram sync, or the keep-on-disk relocation | NOT RUN | Behaviour read from the script bodies and live symlink/mount state |
| Reading monitor database rows, guest update logs, per-guest JSON state, config values, or the managed ignore-list address | NOT RUN | Schema/table names and file metadata only, by design |
| SMART tests, sensor reads via the monitor, or any disk-health run | NOT RUN | Overlap recorded from code and database schema; native `smartd` state read from the unit only |
| Full restore or backup verification | NOT RUN | Outside this ticket; see [pbs-verification.md](pbs-verification.md) |

## NOT VERIFIED

- The exact upstream revision of the installed `flask_server.py` (blob
  `3fea17d185f3` matches neither `v1.2.8` nor `main`) and of the installed
  `customizable_post_install.sh` (size matches `v1.2.8`, blob matches
  neither ref). Both may be intermediate commits or locally tweaked builds;
  the host keeps no build stamp for them.
- Which upstream revision or run wrote the ProxMenux-named IP-forwarding
  sysctl file: no writing code for it exists in the installed tree, and its
  mtime predates the November post-install round recorded in the registry.
- The upstream source path of the monitor systemd unit: the installer
  templates it from a temp directory, and the repository tree search found
  no file by that name.
- Why live `tap*` interfaces read `rp_filter=2` instead of the fwbr helper's
  intended `0` (udev timing against interface creation versus a later
  rewrite was not established; the helper was not run to test it).
- Whether the `DefaultLimitNOFILE` systemd appends from the system-limits
  function were ever applied on this host; only commented distribution
  defaults were found.
- Whether monitor traffic was ever served over TLS on this host: at audit
  time it was plain HTTP with no monitor SSL config present, but earlier
  configurations were not searched for.
- Whether any operator workflow depends on the monitor dashboard or on
  specific menu scripts beyond the scheduled guest-update logs in the share
  tree (log contents were not read). This gates the REMOVE verdicts above.
- Whether the `MaxAuthTries` hardening was applied and later reverted; only
  its backup file and the current absence of an active line are established.
- Provenance of the active forwarding lines in `99-custom.conf` (owner and
  date beyond the file's own mtime), and of the two application rounds
  implied by the September and November sysctl mtimes: contents match the
  installed post-install heredocs, exact run history does not.
- Package upgrade state at audit time; the twelve upgradable packages from
  the issue were not re-counted.

## Sources

- Host evidence: read-only SSH inventory of `/usr/local/bin/menu`,
  `/usr/local/sbin`, the share tree, systemd units, timers and drop-ins,
  `/etc/cron.d`, `/etc/sysctl.d`, `/etc/udev/rules.d`, fail2ban config,
  network `.link` files, live `/proc/sys` values and read-only SQLite
  schema reads, collected 2026-12-10.
- Upstream: `MacRimi/ProxMenux` at `main`, `v1.2.8` and `v1.2.9` via
  `gh api` (repository metadata, root `LICENSE`, per-path blobs, last-commit
  pins, tags and releases); `azlux/log2ram` tag `1.7.2` via `gh api`
  (contents blobs, tag commit, `LICENSE`).
- Local documents: [community-scripts-audit.md](community-scripts-audit.md),
  [host-optimization-audit.md](host-optimization-audit.md),
  [memory-and-swap-policy.md](memory-and-swap-policy.md),
  [upstream-research.md](upstream-research.md),
  [pbs-verification.md](pbs-verification.md).
