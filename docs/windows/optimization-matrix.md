# Optimization matrix

Apply the smallest change that has evidence. Advanced tuning is not a default.

| Area | Default | When to change | Evidence / risk |
|---|---|---|---|
| Firmware | OVMF + q35 + TPM 2.0 | Only if building a legacy guest | Windows 11 needs TPM; q35 gives PCIe. Do not switch after install without recovery planning. |
| CPU model | `host` | Use compatible model for heterogeneous live migration | `host` exposes host flags and performs best on one node. It reduces migration portability. |
| vCPU topology | `sockets=1`, `cores=4` | Licensing or real NUMA topology | Extra sockets rarely help a 4-vCPU guest. |
| CPU pinning | Off | Measured runqueue latency or contention | Pinning reduces scheduler flexibility and does not add capacity. |
| NUMA | Off | Multi-node host and large VM | Useful for large guests; not a default for 8 GiB/4 vCPU. |
| RAM | `memory=8192`, `balloon=8192` | Lower balloon only after driver install | With free-page-reporting, host can reclaim unused guest pages without shrinking the guest maximum. |
| Balloon driver | Installed via guest-tools | Never disable merely because RAM looks full | Windows uses free RAM for standby/cache. Judge by Available/Committed and balloon `free_mem`. |
| Disk bus | SATA during install; VirtIO SCSI optional after drivers | Template builds with snapshot/backup | `vioscsi` must be present before boot-disk migration. |
| Disk options | `ssd=1,discard=on` on thin storage | Validate storage TRIM support | `ssd=1` is only a guest hint. `discard=on` needs compatible thin provisioning. |
| Cache | Default / `none` | Storage-specific validation | Avoid `cache=unsafe`; avoid `writeback` unless NFS/storage evidence supports it. |
| NIC | e1000 during install, VirtIO after drivers | Preserve MAC when switching | `NetKVM` is required before VirtIO NIC is usable. |
| qemu-ga | Enabled | Always enable for management | Provides guest exec, graceful shutdown, and info. It is not the balloon driver. |
| hugepages | Off | Benchmarked low-latency workload | Preallocates memory and conflicts with flexible ballooning. |

## RAM saturation: what it actually means

Observed on VM <windows-test-vmid> before VirtIO drivers:

```text
info balloon: actual=8192 max_mem=8192
API mem=8590589952
qemu RSS ~8.38 GiB
host: 62 GiB total, ~15 GiB available, 15 GiB swap fully used
```

After installing VirtIO guest tools:

```text
API mem dropped to ~2.22 GiB
balloon free_mem ~6.3 GiB
guest total_mem ~8.12 GiB
```

Interpretation:

1. QEMU had reserved the full 8 GiB because the guest could not report free pages.
2. Windows also uses otherwise-free RAM for cache and standby, so “In use” in Task Manager is not the right signal.
3. With the VirtIO balloon driver and `free-page-reporting=on`, the host reclaimed unused pages while the guest retained an 8 GiB maximum.

Use this checklist before blaming Windows:

```bash
qm monitor <VMID> <<'EOF'
info balloon
quit
EOF
pvesh get /nodes/<NODE>/qemu/<VMID>/status/current --output-format json
free -h
```

## Safe order of operations

1. Install VirtIO drivers and qemu-ga.
2. Verify `QEMU-GA` service and balloon counters.
3. Switch NIC to VirtIO with the original MAC.
4. Enable `discard=on` if storage supports it.
5. Only then consider VirtIO SCSI boot disk migration, with snapshot or backup.
6. Pinning, NUMA, and hugepages last, and only with measurements.

## What was applied to VM <windows-test-vmid>

| Change | Result |
|---|---|
| `virtio-win-0.1.302.iso` attached and `virtio-win-guest-tools.exe /s /qn /norestart` run | exit 0 |
| QEMU Guest Agent | `QEMU-GA` Running, Automatic |
| VirtIO NIC | `Red Hat VirtIO Ethernet Adapter` Up |
| Red Hat drivers | Net, System, SCSIAdapter, Display, HIDClass present |
| `net0` | changed from e1000 to VirtIO, MAC `BC:24:11:69:F1:18` preserved |
| `sata1` | `discard=on` added |
| balloon target | left at 8192; free-page reporting already reclaims unused pages |
| CPU/NUMA/hugepages | not changed |
