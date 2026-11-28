# Proxmox VM and SSH agent access guide

This guide turns the evidence gathered on `pve-aoostart0` into a reusable build path for Windows VMs on Proxmox VE and documents the SSH access used by BrowserOS, the data-search stack, and Pi agents. It covers ISO provenance, VirtIO driver installation, post-install optimization, graphics acceleration scope, and the limits that were actually verified. It is written for repeatable test machines, not as a compliance baseline.

Validated reference environment:

| Item | Value |
|---|---|
| Proxmox VE | 9.3.1 (`pve-manager/9.3.1/4cbab754a7da645d`) |
| Kernel | 7.0.14-30-pve |
| QEMU | 11.1 |
| VirtIO drivers | `virtio-win-0.1.302.iso`, SHA-256 `303f7ae40dad495d6ae474fdc571df58958a4dbc5c37a522d80f9a203867949d` |
| Firmware | OVMF, q35, TPM 2.0 |
| Guest | Windows 11 Pro 26300.9457, local account `setup-ai` |

## Quick path

1. Download the official Windows ISO from Microsoft and the stable `virtio-win` ISO from Fedora People.
2. Create the VM with OVMF, q35, TPM 2.0, a temporary e1000 NIC, and both ISOs attached.
3. Inject VirtIO storage/network drivers with DISM or autounattend before Windows first boot.
4. Install Windows, then run `virtio-win-guest-tools.exe /s /qn /norestart` for the full driver set and QEMU Guest Agent.
5. Switch the NIC from e1000 to VirtIO while preserving the MAC, enable `discard=on`, and verify balloon statistics.
6. Use the checklists in [optimization-matrix.md](docs/optimization-matrix.md) before applying advanced tuning.

## Decision table

| Need | Use |
|---|---|
| Repeatable template build | [golden-path.md](docs/golden-path.md), DISM offline injection |
| Single VM from ISO | Windows Setup “Load driver”, then guest-tools installer |
| Existing Windows VM with no VirtIO drivers | [scripts/install-virtio-win.cmd](scripts/install-virtio-win.cmd) helper ISO |
| Unattended Windows setup | [templates/autounattend-virtio.xml](templates/autounattend-virtio.xml) |
| Understand RAM “saturation” | [optimization-matrix.md](docs/optimization-matrix.md) |
| Understand KVM/VirtIO/QXL/virtio-gpu/VFIO | [graphics-acceleration.md](docs/graphics-acceleration.md) |
| Verify claims and provenance | [evidence.md](docs/evidence.md) |
| SSH access for agents and BrowserOS | [ssh-agent-access.md](docs/ssh-agent-access.md) |

## Checklist

- [ ] Official Windows ISO checksum recorded.
- [ ] `virtio-win-0.1.302.iso` checksum recorded.
- [ ] VM uses OVMF, q35, TPM 2.0, and `agent: enabled=1`.
- [ ] VirtIO balloon, Net, SCSI, and QEMU Guest Agent visible in the guest.
- [ ] NIC switched to VirtIO with the original MAC preserved.
- [ ] `discard=on` set only on supported thin storage.
- [ ] No CPU pinning, NUMA, or hugepages applied without measurement.
- [ ] Graphics acceleration documented as guest-agnostic, not Windows-only.
- [ ] SSH access verified with fingerprint `SHA256:02ediBG3o2i8gImcH6kRC8hPpSRwHiuBg6N0kohnw/k`.

## Next step

Start with [golden-path.md](docs/golden-path.md) for the build sequence, then use [known-limits.md](docs/known-limits.md) before changing a production or template VM.

## Repository map

```text
README.md
docs/
  golden-path.md
  optimization-matrix.md
  graphics-acceleration.md
  evidence.md
  known-limits.md
  ssh-agent-access.md
scripts/
  create-windows-vm.sh
  install-virtio-win.cmd
  verify-windows-vm.sh
templates/
  autounattend-virtio.xml
```
