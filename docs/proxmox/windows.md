# Windows test VM

Current Windows guest:

| Field | Value |
|---|---|
| VMID | `136` |
| Name | `windows-test.example` |
| Host | `pve.example` |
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

For guest service and port setup across Windows, Proxmox, and the bridge, see [Windows guest remote-access ports](../remote-access/windows-guest-ports.md). This runbook is redacted and does not assume a fixed guest address.

The operator's physical Windows workstation is separate from VM `136`. It is reached over Tailscale with a dedicated inbound key pair generated on the trusted Linux host, not with the Proxmox workstation key. The workstation also has its own outbound ED25519 key for connections from Windows to Linux hosts. See [Windows workstation SSH key](access.md#windows-workstation-ssh-key) for both key roles, Windows OpenSSH setup, `authorized_keys` placement, and the verified reachability state. Private keys stay outside Git and outside the VM.

Use the Proxmox host first, then the guest agent:

```bash
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@pve.example 'qm config 136'
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@pve.example \
  'qm guest exec 136 -- powershell -NoProfile -Command "Get-Service QEMU-GA; Get-NetAdapter"'
```

Do not assume a fixed IPv4 address. Verify with:

```bash
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@pve.example \
  'qm guest exec 136 -- ipconfig'
```

## RAM interpretation

`balloon free_mem` and guest `FreePhysicalMemory` are free memory inside the guest. Host allocation is reported by `pvesh get /nodes/pve.example/qemu/136/status/current` as `mem`.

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

## Latest setup-ai 4.0.8 acceptance result

Runtime, registry lookup, global install, module listing, Node syntax, and the full dry-run passed on the existing Windows test VM. `npm.cmd test` remains `FAIL`: `tests/launcher-flags.test.mjs` receives `spawn EINVAL` when it invokes its Windows `.cmd` stub through `spawnSync` without a shell. A temporary guest-agent reproduction confirmed that direct spawn returns `EINVAL`, while `shell: true` exits 0 and prints `stub-ok`; its temporary directory was removed and verified absent. The VM was retained; no destroy or cleanup was requested. See [test-matrix.md](test-matrix.md) for the complete evidence.

The guest-agent run used command shims because the PowerShell execution policy blocks `npm.ps1`:

```powershell
node --version
pwsh --version
npm.cmd view @darkrei08/setup-ai@4.0.8 version
npm.cmd install --global @darkrei08/setup-ai@4.0.8
setup-ai.cmd --list
setup-ai.cmd --dry-run --all --verbose
```
