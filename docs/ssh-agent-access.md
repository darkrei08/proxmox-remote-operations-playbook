# SSH access from BrowserOS, data-search stack, and Pi agents

Use this runbook when an agent must operate the Proxmox host directly by SSH. It records the working access pattern from `infra-test-matrix`, which is now published as `proxmox-ssh-access-matrix`.

## Decision

SSH access is key-based only. The private key stays on the operator workstation. The public key is installed on Proxmox as `root@192.168.87.21` (`pve-aoostart0`). BrowserOS, the data-search stack, and Pi agents may run commands through this key, but they must not copy, print, commit, or embed the private key.

Fingerprint of the installed key:

```text
SHA256:02ediBG3o2i8gImcH6kRC8hPpSRwHiuBg6N0kohnw/k
```

## Trusted path

| Component | Allowed use |
|---|---|
| BrowserOS neo | Authenticated Proxmox web UI and terminal workflows that use the workstation SSH key or agent. Do not store the private key in the browser profile. |
| Data-search stack | Research and evidence collection. SSH calls must run from the trusted workstation context with `BatchMode=yes` and `IdentitiesOnly=yes`; do not bake the key into containers. |
| Pi agents | Proxmox inspection and authorized operations through the same key. Use read-only commands by default; mutating commands require an explicit task. |

## Verify access

Run from the trusted workstation:

```bash
ssh -i ~/.ssh/herdr-home \
  -o BatchMode=yes \
  -o IdentitiesOnly=yes \
  -o ConnectTimeout=10 \
  root@192.168.87.21 'hostname; pveversion'
```

Expected host identity:

```text
pve-aoostart0
pve-manager/9.3.1/4cbab754a7da645d
```

Common read-only checks:

```bash
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@192.168.87.21 'qm list'
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@192.168.87.21 'pct list'
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@192.168.87.21 'pvesm list TrueNAS-NFS --content iso'
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@192.168.87.21 'qm config 136'
```

Guest checks:

```bash
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@192.168.87.21 \
  'pct exec 130 -- ip -4 -o addr show dev eth0'

ssh -o BatchMode=yes -o IdentitiesOnly=yes root@192.168.87.21 \
  'qm guest exec 136 -- powershell -NoProfile -Command "Get-Service QEMU-GA"'
```

## Install or refresh the public key

The reusable installer lives in `proxmox-ssh-access-matrix` at `scripts/install-proxmox-public-key.sh`.

```bash
/root/git/personale/proxmox-ssh-access-matrix/scripts/install-proxmox-public-key.sh \
  /root/.ssh/herdr-home.pub
```

The script:

1. Reads only a public key file.
2. Joins a visually wrapped ED25519 public key into one valid line.
3. Validates it with `ssh-keygen -lf -`.
4. Appends it to the Proxmox-managed `authorized_keys` target only if the key is absent.
5. Uses `BatchMode=yes`, `IdentitiesOnly=yes`, and `ConnectTimeout=10`.
6. Prints `key_status=added` or `key_status=present`.

## Proxmox `authorized_keys` metadata

Proxmox links:

```text
/root/.ssh/authorized_keys -> /etc/pve/priv/authorized_keys
```

The canonical target is in `pmxcfs`, with mode `600` and ownership `root:www-data`. Do not unlink it and do not run `chmod` or `chown` on the symlink as a fix. The installer accepts only that canonical target. Ordinary non-managed files still require `700`/`600` and `root:root`.

## Boundaries

- Never commit private keys, passwords, tokens, or full `auth.json`/`ha.json` files.
- Do not run `cat` on `~/.ssh/id_ed25519` or any private-key file.
- Do not use ad-hoc multiline `PUB=` shell values; wrapped keys fail `ssh-keygen -lf -`.
- BrowserOS profiles contain cookies and sessions. Treat them as credential material.
- Pi agents must report which commands ran and what changed.
- `ssh root@192.168.87.21` is host-level access. Use it only for the named test infrastructure.

## Related repository

The SSH procedures, guest inventory, and key installer are maintained in:

```text
/root/git/personale/proxmox-ssh-access-matrix
https://github.com/darkrei08/proxmox-ssh-access-matrix
```

This guide remains the Windows VM build and tuning guide. The SSH matrix repository is the source of truth for access procedures.
