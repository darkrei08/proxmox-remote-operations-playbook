# Backing up large guests on PVE 9.3

Status: documentation plus measured host evidence (2026-12-08/09). No private addresses, hostnames or serials: placeholders only.
Source: local observation on the Proxmox host, `man vzdump`, `man lvmthin`. Web sources were not reachable (no search credentials in that session), so nothing here cites the internet.

## The problem

A large, busy LXC container (237 GiB virtual disk, ~96% used, running agent sessions) could not be backed up to PBS with the default snapshot mode:

- `vzdump` created the storage snapshot, froze and thawed the guest filesystem, then aborted with `interrupted by signal`.
- `strace -f -e trace=signal` showed a `SIGTERM` delivered to a child of `vzdump` by a `pvedaemon` worker, i.e. something asked the API to stop the task. It was not LVM, not thin-pool space, and not the container itself: a small container backed up fine in the same minute (24 s).
- A fallback file-based run (`--mode suspend`) writes the whole container tree to `/var/tmp` on the root LV and filled it to 98%. It had to be stopped and the temp directory removed.

Lesson: a hot backup of a huge, active container is fragile, and the fallback can take the host down with it.

## Verified options (`man vzdump`)

| Option | Meaning |
|---|---|
| `--mode snapshot\|stop\|suspend` | Backup mode, default `snapshot`. `suspend` is file-based for LXC and needs temp space. |
| `--exclude-path <array>` | Exclude files/directories (shell globs). Paths starting with `/` are anchored to the container's root. **LXC only.** |
| `--stopwait <minutes>` | Max wait until a guest is stopped (default 10). |
| `--tmpdir <string>` | Where temporary files go. Critical: point it at a large storage, never the root LV. |
| `--bwlimit <KiB/s>` | Limit I/O bandwidth. |
| `--ionice <0-8>` | I/O priority, 8 = idle. |
| `--zstd <N>` | zstd threads, 0 = half the available cores. |

PBS itself only stores what it is sent: a first full backup reads everything, later ones are incremental for VMs (dirty bitmap) and deduplicated for containers.

## Practices to apply

1. **Do not back up a huge working container while it is in use.** Either exclude it from the nightly job (done for the agent container) or schedule it in a quiet window.
2. **Shrink the backup instead of growing it**: `--exclude-path` the regenerable trees (git checkouts, docker overlay, package and build caches). A container whose `/root/git` is 72 GiB and whose docker store is 47 GiB can be backed up in minutes once those are excluded.
3. **Never leave `--tmpdir` at the default** for file-based modes on a host whose root LV is small.
4. **One guest at a time.** `vzdump` serializes on a global lock anyway; do not queue several jobs that will each wait and then race for thin-pool space.
5. **Watch the thin pool.** LVM warns while the sum of thin volumes exceeds the pool; keep the health monitor running (see `scripts/proxmox/disk-health.sh`) and keep headroom for the snapshots that exist during a backup.
6. **Verify and garbage-collect on PBS** so aborted backups do not stay as incomplete snapshots and inflate usage.

## Example commands

Excluded backup of one container from a quiet window:

```bash
vzdump <ctid> --storage <pbs-storage> --mode snapshot --compress zstd \
  --exclude-path /root/git --exclude-path /var/lib/docker \
  --exclude-path /root/.cache --notes-template '{{guestname}} - {{vmid}} - {{cluster}}'
```

File-based fallback with temp files on a large storage:

```bash
vzdump <ctid> --storage <pbs-storage> --mode suspend --compress zstd --tmpdir /mnt/<big-storage>/tmp
```

VM with the guest stopped first (vzdump restarts it afterwards):

```bash
vzdump <vmid> --storage <pbs-storage> --mode stop --compress zstd --stopwait 20
```

Inspection after any backup:

```bash
pvesm status --storage <pbs-storage>
lvs -o lv_name,lv_size,data_percent,metadata_percent
```

## Rerunning this safely

- Check the guest is not locked: `pct status <ctid>` / `qm status <vmid>` and look for `lock: backup`; a stale lock is removed with `pct unlock <ctid>` or `qm unlock <vmid>`.
- Look for leftover snapshots before retrying: `lvs -o lv_name | grep vzdump`.
- Run long backups as a transient systemd unit (`systemd-run --unit=... --collect <script>`) so closing the SSH session does not kill them. A detached `setsid nohup` process still died with its login session on this host.
