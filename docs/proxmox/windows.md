# Windows test VM

Current Windows guest:

| Field | Value |
|---|---|
| VMID | `<windows-test-vmid>` |
| Name | `windows-test.example` |
| Host | `pve.example` |
| OS | Windows 11 Pro 26300.9457 |
| Firmware | OVMF, q35, TPM 2.0 |
| CPU/RAM | 4 vCPU `cpu: host`, 8 GiB |
| Disk | 64 GiB SATA SSD, `discard=on` |
| NIC | VirtIO, MAC `<virtio-nic-mac>` |
| Guest agent | `QEMU-GA` Running, Automatic |
| Drivers | virtio-win 0.1.302 guest tools installed |
| Previous VM | VM <windows-vmid> deleted with `--purge`, no backup |

The VM was installed from the WinUtil-modified ISO `<storage>:iso/win11-modified.iso`. Both `virtio-win-0.1.285.iso` and `virtio-win-0.1.302.iso` remain available in the same <storage> ISO storage.

## Access

For guest service and port setup across Windows, Proxmox, and the bridge, see [Windows guest remote-access ports](../remote-access/windows-guest-ports.md). This runbook is redacted and does not assume a fixed guest address.

The operator's physical Windows workstation is separate from VM `<windows-test-vmid>`. It is reached over Tailscale with a dedicated inbound key pair generated on the trusted Linux host, not with the Proxmox workstation key. The workstation also has its own outbound ED25519 key for connections from Windows to Linux hosts. See [Windows workstation SSH key](access.md#windows-workstation-ssh-key) for both key roles, Windows OpenSSH setup, `authorized_keys` placement, and the verified reachability state. Private keys stay outside Git and outside the VM.

Use the Proxmox host first, then the guest agent:

```bash
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@pve.example 'qm config <windows-test-vmid>'
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@pve.example \
  'qm guest exec <windows-test-vmid> -- powershell -NoProfile -Command "Get-Service QEMU-GA; Get-NetAdapter"'
```

Do not assume a fixed IPv4 address. Verify with:

```bash
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@pve.example \
  'qm guest exec <windows-test-vmid> -- ipconfig'
```

## RAM interpretation

`balloon free_mem` and guest `FreePhysicalMemory` are free memory inside the guest. Host allocation is reported by `pvesh get /nodes/pve.example/qemu/<windows-test-vmid>/status/current` as `mem`.

After VirtIO driver installation:

- API `mem` dropped from ~8.00 GiB to ~2.07 GiB, later ~1.81 GiB.
- `balloon free_mem` is ~6.13 GiB.
- Guest `FreePhysicalMemory` is ~6.04 GiB.

This is expected free-page reporting, not host RAM growth.

## Boundaries

- This is a test guest, not a production or compliance baseline.
- No snapshot or backup exists for VM <windows-vmid> or VM <windows-test-vmid>.
- CPU pinning, NUMA, hugepages, VFIO, and boot-disk bus migration were not applied.
- Windows build and tuning details are in [Windows operations](../windows/README.md).

## Historical setup-ai 4.0.8 acceptance result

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

## Published setup-ai 4.0.9 effective-install result

The existing VM <windows-test-vmid> was tested through QEMU Guest Agent with the published 4.0.9 package. `npm.cmd install --global`, the TOON 2.3.0 prerequisite, `npm.cmd test`, `--list`, and `--dry-run --all --verbose` passed. The real core command (`setup-ai.cmd --yes --verbose`) and the real full command (`setup-ai.cmd --all --yes --verbose`) both failed at the Windows `base` module because `winget` is unavailable and cannot install `Git.Git`. The VM was retained with the test installation; no production guest was touched.

The exact effective command set was:

```powershell
$env:Path = "$env:APPDATA\npm;C:\Program Files\nodejs;C:\Program Files\PowerShell\7;" + $env:Path
npm.cmd install --global --no-audit --no-fund @darkrei08/setup-ai@4.0.9
npm.cmd install --global --no-audit --no-fund @toon-format/cli@2.3.0
npm.cmd test
setup-ai.cmd --list
setup-ai.cmd --dry-run --all --verbose
setup-ai.cmd --yes --verbose
setup-ai.cmd --all --yes --verbose
```

Result: package and dry-run checks `PASS`; effective installer `FAIL` pending a Windows environment with App Installer/`winget` available. See [test-matrix.md](test-matrix.md) for the cross-platform record.

## Published setup-ai 4.0.11 effective-install result

The same VM <windows-test-vmid> was tested through QEMU Guest Agent with the published 4.0.11 package. Runtime: Node 26.13.1, npm 11.20.0, PowerShell 7.6.10.

| Command | Result |
|---|---|
| `npm.cmd install --global --no-audit --no-fund @darkrei08/setup-ai@4.0.11` | PASS |
| `npm.cmd view @darkrei08/setup-ai@4.0.11 version` | PASS: `4.0.11` |
| `npm.cmd test` | PASS: menu tests, Windows launcher flags, and context tool declarations with TOON/LEA runtime verification |
| `setup-ai.cmd --list` | PASS |
| `setup-ai.cmd --dry-run --all --verbose` | PASS: exit 0, 26 modules planned, `DRY RUN: nothing was installed, nothing was written`. The launcher prints no `Run summary` line, so this row is classified from the exit code and that message |
| `setup-ai.cmd --only graphify --yes --verbose` | FAIL: `tree-sitter==0.25.2` build fails with `Microsoft Visual C++ 14.0 or greater is required` |
| `setup-ai.cmd --only llmlingua --yes --verbose` | PASS: 309 s, Python 3.12.16 venv with `llmlingua` 0.2.2 and `torch` 2.6.0+cpu verified |
| `setup-ai.cmd --yes --verbose` | FAIL: `base` module, `winget not available; cannot install 'Git.Git'` (3 s) |
| `setup-ai.cmd --all --yes --verbose` | FAIL: same `base` module failure (3 s) |

So the 4.0.11 `uv` provisioning fix holds on Windows for `llmlingua`, while `graphify` needs the MSVC build tools and the core and `--all` paths still need `winget`. The VM was retained; the installer finished at 16:54 guest local time and a follow-up process query found no `uv`, `python`, `node`, or `setup-ai` process left running. The guest-side logs are under `%TEMP%\setup-ai-411-effective\`.
