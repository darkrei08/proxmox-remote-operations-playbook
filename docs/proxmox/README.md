# Proxmox SSH Access Matrix

This document is the source-of-truth entry point for direct SSH access to the Proxmox host `pve-aoostart0` (`192.168.87.21`) and its test guests. It is optimized for BrowserOS neo, the local data-search stack, and Pi agents that need repeatable commands without guessing host addresses, key handling, or Proxmox-managed file permissions.

Private keys, passwords, tokens, and ISO images stay outside Git. This repository stores procedures, public fingerprints, and safe scripts only.

## Authorized consumers

| Consumer | Allowed use | Boundary |
|---|---|---|
| BrowserOS neo | Authenticated Proxmox UI work and terminal workflows that use the workstation SSH key or agent | Never store the private key in the browser profile |
| Data-search stack | Evidence collection and read-only inspection through SSH | Do not bake the key into containers |
| Pi agents | Authorized Proxmox inspection and operations | Read-only by default; mutations require an explicit task |

## Current guests

| VMID | Hostname | OS | Observed address | Size | State |
|---:|---|---|---|---|---|
| 130 | `setup-ai-debian-test` | Debian 13 | `192.168.87.13` | 2 vCPU, 2 GiB, 16 GiB | running |
| 133 | `setup-ai-arch-test` | Arch Linux | `192.168.87.14` | 2 vCPU, 2 GiB, 16 GiB | running |
| 134 | `setup-ai-fedora-test` | Fedora 44 | `192.168.87.20` | 2 vCPU, 2 GiB, 16 GiB | running |
| 136 | `setup-ai-windows-winutil` | Windows 11 Pro | DHCP, check before use | 4 vCPU, 8 GiB, 64 GiB | running |

Addresses are DHCP observations, not reservations. Recheck with `pct exec <VMID> -- ip -4 -o addr show dev eth0` for LXC or `qm guest exec <VMID> -- ipconfig` for Windows.

## Quick path

1. Read [SSH access](access.md) before adding SSH access.
2. Read [test-matrix.md](test-matrix.md) before running a test.
3. Read [windows.md](windows.md) before touching the Windows VM.
4. Read [Ansible automation evidence](ansible-automation.md) before using the scaffold.
5. Keep guests on `vmbr0`, isolated from production.
5. Never commit private keys or credentials.

## Boundaries

- Proxmox node: `pve-aoostart0` (`192.168.87.21`).
- Protected containers: CT `128` and `129`; do not touch them.
- Test guests use VMIDs `130`, `133`, `134`, and `136`.
- VM 135 was deleted with `--purge` after verification; no backup or snapshot was created.
- Windows build and tuning details live in [Windows operations](../windows/README.md).

## Consolidated repository

This access matrix is part of the consolidated playbook. The source repository history remains available in the target repository's Git history; the standalone source repository is not modified by this consolidation.
