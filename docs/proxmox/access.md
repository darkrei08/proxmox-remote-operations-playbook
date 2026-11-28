# SSH access

## Trusted path

Use a public SSH key only. The private key remains on the operator workstation and is never copied to Proxmox, an LXC, a Windows guest, this repository, a browser profile, or a data-search container.

Installed host key fingerprint:

```text
SHA256:02ediBG3o2i8gImcH6kRC8hPpSRwHiuBg6N0kohnw/k
```

Verify direct host access:

```bash
ssh -i ~/.ssh/herdr-home \
  -o BatchMode=yes \
  -o IdentitiesOnly=yes \
  -o ConnectTimeout=10 \
  root@192.168.87.21 'hostname; pveversion'
```

Expected:

```text
pve-aoostart0
pve-manager/9.3.1/4cbab754a7da645d
```

The same trusted workstation path is used by BrowserOS, the data-search stack, and Pi agents. Agents must report the exact commands run and what changed; host-level access is limited to the named test infrastructure.

## BrowserOS, data-search stack, and Pi agents

These consumers may execute Proxmox operations through the trusted workstation SSH key or agent. Use `BatchMode=yes` and `IdentitiesOnly=yes`. Do not place private keys inside BrowserOS profiles, Docker containers, crawler caches, or committed files. Browser profiles contain cookies and sessions; treat them as credential material.

Read-only examples:

```bash
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@192.168.87.21 'qm list'
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@192.168.87.21 'pct list'
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@192.168.87.21 'pvesm list TrueNAS-NFS --content iso'
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@192.168.87.21 'qm config 136'
```

Guest examples:

```bash
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@192.168.87.21 \
  'pct exec 130 -- ip -4 -o addr show dev eth0'

ssh -o BatchMode=yes -o IdentitiesOnly=yes root@192.168.87.21 \
  'qm guest exec 136 -- ipconfig'
```

Mutating commands require an explicit task and must be reported with exact command, exit code, and observed result.

## Guest public-key installation

Confirm the current guest address from Proxmox:

```bash
ssh root@192.168.87.21 'for id in 130 133 134; do printf "%s " "$id"; pct exec "$id" -- ip -4 -o addr show dev eth0; done'
```

Install a public key inside each Linux guest from a trusted terminal. Replace `PUBLIC_KEY` with one complete `ssh-ed25519 ...` line:

```bash
PUBLIC_KEY='ssh-ed25519 AAAA... operator'
for id in 130 133 134; do
  ssh root@192.168.87.21 "pct exec $id -- bash -c 'install -d -m 700 /root/.ssh; printf \"%s\\n\" \"$PUBLIC_KEY\" > /root/.ssh/authorized_keys; chmod 600 /root/.ssh/authorized_keys'"
done
```

Verify:

```bash
ssh root@192.168.87.21 'for id in 130 133 134; do pct exec "$id" -- stat -c "%a %U %G" /root/.ssh/authorized_keys; done'
```

## Proxmox host key installation

The reusable installer is [`scripts/proxmox/install-proxmox-public-key.sh`](../../scripts/proxmox/install-proxmox-public-key.sh).

```bash
scripts/proxmox/install-proxmox-public-key.sh \
  /root/.ssh/herdr-home.pub
```

The script joins wrapped fields, validates with `ssh-keygen -lf -`, uses `BatchMode=yes`, `IdentitiesOnly=yes`, and `ConnectTimeout=10`, and changes the remote host only after validation. It prints `key_status=added` or `key_status=present`.

## Proxmox `authorized_keys` metadata

Proxmox links:

```text
/root/.ssh/authorized_keys -> /etc/pve/priv/authorized_keys
```

The canonical target is in `pmxcfs`, with mode `600` and ownership `root:www-data`. Do not unlink it and do not run `chmod` or `chown` on the symlink as a fix. The installer accepts only that canonical target. Ordinary non-managed files still require `700`/`600` and `root:root`.

Do not replace the script with an ad-hoc multiline `PUB` command. A wrapped value makes `ssh-keygen -lf -` reject the input.

## Public-key file and repository destination

The selected public-key source file on the operator workstation is `/root/.ssh/herdr-home.pub`. There is deliberately no repository destination for public-key files. Keep the key outside Git and install it only through the trusted terminal procedure above.

Inspect a public key without exposing the private key:

```bash
ssh-keygen -lf ~/.ssh/herdr-home.pub
```

Never run `cat` on `~/.ssh/id_ed25519` or any other private-key file.

## Useful SSH flags

- `-i PATH`: select the private key.
- `-o IdentitiesOnly=yes`: use only the selected key.
- `-o BatchMode=yes`: never ask for a password.
- `-o ConnectTimeout=10`: fail fast.
- `-v`, `-vv`, `-vvv`: increase diagnostics without printing private keys.

## Local SSH config

Keep host-specific aliases in the operator's `~/.ssh/config`, outside Git. Use `Host pve` for `root@192.168.87.21` only if the operator has verified the host key fingerprint.
