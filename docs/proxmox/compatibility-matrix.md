# LXC and VM compatibility matrix

Source ticket: [P-Erdr #64, host-node Proxmox LXC/VM compatibility matrix guidance](https://github.com/darkrei08/pi-herdr-orchestration/issues/64) (CLOSED). P-Erdr remains the source of the routing rule; this repository owns the Proxmox operational detail. Delivery record: P-Erdr PR #65/#66 for the references, PR #71 and commit `e32b349` for the task log.

Local issue: <https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/4>

## Route decision

For pre-production validation of commits and tasks, use a disposable LXC or VM guest created on the Proxmox host node and run the checks inside that guest. Do not substitute Docker Compose on the machine that runs Pi when the host-node guest route is available. Fall back to the container route only when the host-node route is unavailable, and state that reason in the evidence.

Every executed row records four facts: guest image, host, checks, cleanup result. A row without all four is `NOT RUN`, not supported.

## Placeholders

| Placeholder | Meaning |
|---|---|
| `<pve-node>` | Proxmox VE node hostname |
| `<storage>` | Storage ID holding templates or ISOs |
| `<template-or-iso>` | LXC template or VM ISO used for the row |
| `<vmid>` | Disposable guest ID, outside the protected and existing test range |

No private hostname, storage name, guest ID, or IPv4 address appears in this document. Commands are illustrative patterns and were not executed for this mapping.

## Matrix

| Workload | Route | Guest image placeholder | Status | Required evidence |
|---|---|---|---|---|
| Docker-free CLI and package checks | Unprivileged LXC | `<template-or-iso>` on `<storage>`, Debian-family rootfs | NOT RUN | In-guest runtime versions, command and exit code per check, cleanup of `<vmid>` |
| Docker-free CLI and package checks | Unprivileged LXC | `<template-or-iso>` on `<storage>`, Arch-family rootfs | NOT RUN | Same as above |
| Docker-free CLI and package checks | Unprivileged LXC | `<template-or-iso>` on `<storage>`, Fedora-family rootfs | NOT RUN | Same as above |
| Docker or Podman inside a guest | Privileged LXC or VM with nesting | `<template-or-iso>` on `<storage>` | BLOCKED | Explicit per-action approval; nested LXC/Incus was unavailable in the source session, so this row needs a stated fallback |
| Windows-only tooling | VM, q35/OVMF | Windows ISO from `<storage>` | NOT RUN | Guest agent state, in-guest runtime versions, cleanup; see [test-matrix.md](test-matrix.md) for the current Windows audit state |
| Docker Compose fallback | Container on the Pi workstation | Pinned image tags | BLOCKED | Pinned images present locally; the source runner refuses to pull, so absent images leave the row blocked |

`BLOCKED` rows need a decision from the requesting task, not a documentation change. `NOT RUN` rows stay open until someone records the evidence below.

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

`pct create`, `pct destroy`, `qm create`, `qm destroy`, `pveam download`, storage allocation, and snapshot or rollback operations change host state. Each one requires an explicit per-action approval in the requesting task, a disposable guest ID, and a recorded cleanup command with its exit code. None was run for this document.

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

- Live guest provisioning was NOT RUN. No Proxmox host was contacted while writing this document, so every row remains `NOT RUN` or `BLOCKED`.
- Use disposable guests only. Protected containers, production guests, and existing test guests are out of scope for matrix work.
- Keep placeholders in shared docs. Private hostnames, storage names, credentials, and IPv4 addresses do not belong here.
- Do not enable nesting or privileged mode to make a row pass; if a workload needs it, record the row as `BLOCKED` and ask for a decision.
- Delete every disposable guest after the checks and record the cleanup result; a row without cleanup evidence is incomplete.
