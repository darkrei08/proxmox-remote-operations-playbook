# LXC and VM compatibility matrix

Source ticket: [P-Erdr #64, host-node Proxmox LXC/VM compatibility matrix guidance](https://github.com/darkrei08/pi-herdr-orchestration/issues/64) (CLOSED). P-Erdr remains the source of the routing rule; this repository owns the Proxmox operational detail. Delivery record: P-Erdr PR #65/#66 for the references, PR #71 and commit `e32b349` for the task log.

Local issue: <https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/4>

## Route decision

For pre-production validation of commits and tasks, use a disposable LXC or VM guest created on the Proxmox host node and run the checks inside that guest. Do not substitute Docker Compose on the machine that runs Pi when the host-node guest route is available. Fall back to the container route only when the host-node route is unavailable, and state that reason in the evidence.

Every executed evidence record must capture four facts: guest image, host, checks, and cleanup result. Shared documentation may redact hostnames and guest IDs; that redaction does not turn an executed row into `NOT RUN`. A row without an underlying record containing all four facts is `NOT RUN`, not supported.

## Fallback when no Proxmox host is available

If no approved Proxmox host is reachable or available for disposable guests, run the same package and installer checks locally in Docker instead of abandoning the test. Use one disposable container per claimed Linux family with pinned image tags, mount the repository or package fixture read-only, and keep any writable install state in a disposable scratch path. Record the fallback reason, image tag, exact command, exit code, proving output, and container cleanup.

The Docker route verifies the installer and package behavior in the named distribution, but it does not prove Proxmox LXC compatibility. Keep the LXC/VM row `NOT RUN` when no host test exists; report the Docker result separately as container evidence. If a later Proxmox host becomes available, repeat the real LXC matrix before changing the host compatibility status.

## Placeholders

| Placeholder | Meaning |
|---|---|
| `<pve-node>` | Proxmox VE node hostname |
| `<storage>` | Storage ID holding templates or ISOs |
| `<template-or-iso>` | LXC template or VM ISO used for the row |
| `<vmid>` | Disposable guest ID, outside the protected and existing test range |

No private hostname, storage name, guest ID, or IPv4 address appears in this document. Commands are illustrative patterns; the latest authorized Docker-free LXC evidence is summarized below and detailed in [test-matrix.md](test-matrix.md).

## Matrix

| Workload | Route | Guest image placeholder | Status | Required evidence |
|---|---|---|---|---|
| Docker-free CLI and package checks | Unprivileged LXC with `nesting=1` | `<template-or-iso>` on `<storage>`, Debian-family rootfs | PASS (4.0.11 package/dry-run) | Published setup-ai 4.0.11: `bash -n`, `node --check`, `npm test`, `--list`, and the full dry-run passed with `modules_failed=0`; the effective installer run is FAIL; see [test-matrix.md](test-matrix.md) |
| Docker-free CLI and package checks | Unprivileged LXC with `nesting=1` | `<template-or-iso>` on `<storage>`, Arch-family rootfs | PASS (4.0.11 package/dry-run) | Published setup-ai 4.0.11: same five checks passed with `modules_failed=0` after the documented keyring and pacman sandbox workarounds inside the disposable guest; the effective installer run is FAIL; see [test-matrix.md](test-matrix.md) |
| Docker-free CLI and package checks | Unprivileged LXC with `nesting=1` | `<template-or-iso>` on `<storage>`, Fedora-family rootfs | PASS (4.0.11 package/dry-run) | Published setup-ai 4.0.11: same five checks passed with `modules_failed=0`; the effective installer run is FAIL; see [test-matrix.md](test-matrix.md) |
| Docker-free CLI and package checks | Local Docker fallback | Pinned Debian, Arch, and Fedora images | FAIL | Proxmox host unavailable from the runner; local 4.0.7 tarball checks exited 0 with `modules_failed=0` and `steps_failed=0`, but `gentle-ai` still logged `installer_missing`; this does not establish LXC compatibility; see [test-matrix.md](test-matrix.md) |
| Effective setup-ai installation | Unprivileged LXC with `nesting=1` | Debian 13, Arch Linux, and Fedora 44 disposable guests | FAIL (4.0.11) | Package install, tests, list, and dry-run passed; `graphify` and `llmlingua` now install and verify, but core and `--all` still stop in `dotenv/setup_env.sh` (missing `gentle-ai` package skill on Debian and Arch, unsupported Fedora ID on Fedora 44). Temporary guests and LVM volumes were purged and verified absent; see [test-matrix.md](test-matrix.md) |
| Effective setup-ai installation | Windows VM, q35/OVMF | Windows 11 Pro test VM <windows-test-vmid> | FAIL (4.0.11) | Package install, tests, list, and dry-run passed; `llmlingua` installed and verified CPU-only, `graphify` fails because `tree-sitter` needs MSVC 14+, and core and `--all` fail at the base module because `winget` is unavailable for `Git.Git`. VM retained; see [test-matrix.md](test-matrix.md) |
| Docker or Podman inside a guest | Privileged LXC or VM with nesting | `<template-or-iso>` on `<storage>` | BLOCKED | Explicit per-action approval; nested LXC/Incus was unavailable in the source session, so this row needs a stated fallback |
| Windows-only tooling | VM, q35/OVMF | Windows 11 Pro test VM | PASS (4.0.11 package checks) | Published 4.0.11: Node, PowerShell, global install, `--list`, `npm.cmd test` (menu, launcher flags, context tools), and the dry-run passed with exit 0. The historical 4.0.8 `spawn EINVAL` failure in `tests/launcher-flags.test.mjs` is fixed in 4.0.11 and retained only as history in [test-matrix.md](test-matrix.md) |
| Docker Compose fallback | Container on the Pi workstation | Pinned image tags | BLOCKED | Pinned images present locally; the source runner refuses to pull, so absent images leave the row blocked |

All 4.0.11 LXC rows ran as unprivileged guests with `nesting=1`. The logs do not show that nesting was required, and the no-nesting LXC profile was not exercised, so it remains unverified for 4.0.11; those rows must not be read as a pass for the default no-nesting profile.

`BLOCKED` rows need a decision from the requesting task, not a documentation change. `NOT RUN` rows stay open until someone records the evidence below. A `FAIL` row has executable evidence but does not establish compatibility.

## Read-only validation patterns

These commands inspect state and change nothing. They prove the guest exists and what it runs; they do not prove a compatibility row passed.

```bash
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@<pve-node> 'pveversion'
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@<pve-node> 'pct list'
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@<pve-node> 'qm list'
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@<pve-node> 'pvesm status'
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@<pve-node> 'pct config <vmid>'
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@<pve-node> 'qm config <vmid>'
```

Guest-scoped reads:

```bash
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@<pve-node> \
  'pct exec <vmid> -- uname -a'

ssh -o BatchMode=yes -o IdentitiesOnly=yes root@<pve-node> \
  'qm guest exec <vmid> -- cmd /c ver'

ssh -o BatchMode=yes -o IdentitiesOnly=yes root@<pve-node> \
  'pvesh get /nodes/<pve-node>/lxc/<vmid>/status/current'

ssh -o BatchMode=yes -o IdentitiesOnly=yes root@<pve-node> \
  'pvesh get /nodes/<pve-node>/qemu/<vmid>/status/current'
```

Do not assume a fixed IPv4 address. Addresses come from DHCP in the documented test guests; verify inside the guest with `ip -4 -o addr show dev eth0` for LXC or `ipconfig` through the guest agent for a VM.

## Mutating operations

`pct create`, `pct destroy`, `qm create`, `qm destroy`, `pveam download`, storage allocation, and snapshot or rollback operations change host state. Each one requires an explicit per-action approval in the requesting task, a disposable guest ID, and a recorded cleanup command with its exit code. No mutating operation was run while editing this document; the separately authorized latest run is summarized in [test-matrix.md](test-matrix.md).

## Row evidence template

| Field | Value |
|---|---|
| Guest image | `<template-or-iso>` on `<storage>` |
| Host | `<pve-node>` |
| Guest ID | `<vmid>` |
| In-guest runtime | exact versions, for example `node --version` output |
| Checks | command, exit code, and observed result |
| Cleanup | command used to remove the disposable guest and its result |
| Status | `PASS`, `FAIL`, `BLOCKED`, or `NOT RUN` |

## Boundaries

- The 4.0.11 run repeated the real Proxmox route for Debian, Arch, and Fedora as unprivileged guests with `nesting=1`, and the Windows VM without nesting. Package checks and dry-run passed on all four; `graphify` and `llmlingua` install on Linux and `llmlingua` on Windows; effective core and `--all` remain `FAIL` on the `dotenv` module (Linux) and the `base`/`winget` boundary plus `graphify`'s MSVC requirement (Windows). The exact commands, runtimes, guest prerequisites, and cleanup result are recorded in [test-matrix.md](test-matrix.md).
- The separately authorized package/dry-run LXC run used published setup-ai 4.0.8 and passed for Debian, Arch, and Fedora. A later effective-install run used published 4.0.9 and failed in the installer on all three Linux families: `dotenv/setup_env.sh` returned 1, and `--all` stopped at missing `uv` in `graphify`. The exact commands, runtimes, Arch sandbox workaround, and cleanup result are recorded in [test-matrix.md](test-matrix.md).
- Use disposable guests only. Protected containers, production guests, and existing test guests are out of scope for matrix work.
- Keep placeholders in shared docs. Private hostnames, storage names, credentials, and IPv4 addresses do not belong here.
- Do not enable nesting or privileged mode to make a row pass; if a workload needs it, record the row as `BLOCKED` and ask for a decision. The 4.0.11 LXC rows did use `nesting=1`; they are recorded with that profile, the logs do not show nesting was required, and a no-nesting rerun is still open, so the rows are not a decision to enable nesting.
- Delete every disposable guest after the checks and record the cleanup result; a row without cleanup evidence is incomplete.
