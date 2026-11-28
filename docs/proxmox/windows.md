# Windows test VM

Current Windows guest:

| Field | Value |
|---|---|
| VMID | `136` |
| Name | `setup-ai-windows-winutil` |
| Host | `pve-aoostart0` (`192.168.87.21`) |
| OS | Windows 11 Pro 26300.9457 |
| Firmware | OVMF, q35, TPM 2.0 |
| CPU/RAM | 4 vCPU `cpu: host`, 8 GiB |
| Disk | 64 GiB SATA SSD, `discard=on` |
| NIC | VirtIO, MAC `BC:24:11:69:F1:18` |
| Guest agent | `QEMU-GA` Running, Automatic |
| Drivers | virtio-win 0.1.302 guest tools installed |
| Previous VM | VM 135 deleted with `--purge`, no backup |

The VM was installed from the WinUtil-modified ISO `TrueNAS-NFS:iso/win11-modified.iso`. Both `virtio-win-0.1.285.iso` and `virtio-win-0.1.302.iso` remain available in the same TrueNAS-NFS ISO storage.

## Access

Use the Proxmox host first, then the guest agent:

```bash
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@192.168.87.21 'qm config 136'
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@192.168.87.21 \
  'qm guest exec 136 -- powershell -NoProfile -Command "Get-Service QEMU-GA; Get-NetAdapter"'
```

Do not assume a fixed IPv4 address. Verify with:

```bash
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@192.168.87.21 \
  'qm guest exec 136 -- ipconfig'
```

## RAM interpretation

`balloon free_mem` and guest `FreePhysicalMemory` are free memory inside the guest. Host allocation is reported by `pvesh get /nodes/pve-aoostart0/qemu/136/status/current` as `mem`.

After VirtIO driver installation:

- API `mem` dropped from ~8.00 GiB to ~2.07 GiB, later ~1.81 GiB.
- `balloon free_mem` is ~6.13 GiB.
- Guest `FreePhysicalMemory` is ~6.04 GiB.

This is expected free-page reporting, not host RAM growth.

## Boundaries

- This is a test guest, not a production or compliance baseline.
- No snapshot or backup exists for VM 135 or VM 136.
- CPU pinning, NUMA, hugepages, VFIO, and boot-disk bus migration were not applied.
- Windows build and tuning details are in [Windows operations](../windows/README.md).

## Acceptance checks still pending

```powershell
node --version
pwsh --version
npm view @darkrei08/setup-ai@4.0.6 version
npm install --global @darkrei08/setup-ai@4.0.6
setup-ai --list
setup-ai --dry-run --all --verbose
```
