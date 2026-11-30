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
  root@pve.example 'hostname; pveversion'
```

Expected:

```text
pve.example
pve-manager/9.3.1/4cbab754a7da645d
```

The same trusted workstation path is used by BrowserOS, the data-search stack, and Pi agents. Agents must report the exact commands run and what changed; host-level access is limited to the named test infrastructure.

## BrowserOS, data-search stack, and Pi agents

These consumers may execute Proxmox operations through the trusted workstation SSH key or agent. Use `BatchMode=yes` and `IdentitiesOnly=yes`. Do not place private keys inside BrowserOS profiles, Docker containers, crawler caches, or committed files. Browser profiles contain cookies and sessions; treat them as credential material.

Read-only examples:

```bash
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@pve.example 'qm list'
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@pve.example 'pct list'
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@pve.example 'pvesm list TrueNAS-NFS --content iso'
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@pve.example 'qm config 136'
```

Guest examples:

```bash
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@pve.example \
  'pct exec 130 -- ip -4 -o addr show dev eth0'

ssh -o BatchMode=yes -o IdentitiesOnly=yes root@pve.example \
  'qm guest exec 136 -- ipconfig'
```

Mutating commands require an explicit task and must be reported with exact command, exit code, and observed result.

## Windows workstation SSH key

Use dedicated keys for the operator's Windows workstation; do not reuse the Proxmox workstation key.

Two key roles are kept separate:

| Role | Private key location | What it authenticates |
|---|---|---|
| Inbound to Windows | trusted Linux workstation, outside this repository | Linux agents connect to Windows `sshd` as `Ema-pc` over Tailscale. |
| Outbound from Windows | `C:\Users\Ema-pc\.ssh\id_ed25519_windows_to_herdr` | Windows connects to Linux hosts such as the Herdr host. |

The inbound private key generated on the trusted Linux host is `/tmp/windows-desktop-ed25519` with mode `600`; the public key is `/tmp/windows-desktop-ed25519.pub` with mode `644`. Its fingerprint is:

```text
SHA256:9UXT/sdnCjlwxDZpMr2Zxfa8fP593WGNwdtW3PKP6tQ windows-desktop-tailscale (ED25519)
```

Move the key out of `/tmp` before using it for an ongoing workflow:

```bash
install -d -m 700 ~/.ssh
install -m 600 /tmp/windows-desktop-ed25519 ~/.ssh/windows-desktop-ed25519
install -m 644 /tmp/windows-desktop-ed25519.pub ~/.ssh/windows-desktop-ed25519.pub
ssh-keygen -lf ~/.ssh/windows-desktop-ed25519.pub
```

Never copy any private key into Git, BrowserOS, a data-search container, a Windows share, or Taildrop. The inbound public key was delivered to the online Tailscale Windows peer with `tailscale file cp /tmp/windows-desktop-ed25519.pub <windows-peer>:` (exit `0`) and is installed in `C:\ProgramData\ssh\administrators_authorized_keys`. The key line is validated before use; only the public half is processed by the setup script.

The Windows-owned outbound key was generated locally on Windows with:

```powershell
$keyPath = "$env:USERPROFILE\.ssh\id_ed25519_windows_to_herdr"
ssh-keygen.exe -q -t ed25519 -C "windows-to-herdr" -f $keyPath
ssh-keygen.exe -lf "$keyPath.pub"
Get-Content "$keyPath.pub"
```

Its verified fingerprint is:

```text
256 SHA256:OLS2TWj4UcvbmYb1VwniEbFWevu/ChErw94WPjGtlrA windows-to-herdr (ED25519)
```

The matching public key is:

```text
ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIE3kNS/lKrR0wuzaQd1eqiGZV3YuYephnmiZ24VAMk5v windows-to-herdr
```

Keep this private key in `C:\Users\Ema-pc\.ssh` and do not copy it to another device. To authorize outbound access to a Linux target, append only the public line to that target's `~/.ssh/authorized_keys` with the target account's normal key-installation procedure, then connect with `ssh -i $keyPath <user>@<host>`.

The Windows PC must run the native Windows OpenSSH Server (`sshd`) and accept inbound TCP/22 over Tailscale. Tailscale's own SSH server is not supported on Windows, so `tailscale set --ssh` is not a substitute. On Windows, from an elevated PowerShell prompt:

```powershell
Add-WindowsCapability -Online -Name ('OpenSSH.Server~~~~0.0.1.' + '0')
Start-Service sshd
Set-Service -Name sshd -StartupType Automatic
```

For an administrator account, install the public key in `C:\ProgramData\ssh\administrators_authorized_keys` and restrict the ACL:

```powershell
$publicKey = '<one complete ssh-ed25519 line>'
$keyPath = 'C:\ProgramData\ssh\administrators_authorized_keys'
New-Item -ItemType Directory -Force -Path 'C:\ProgramData\ssh'
Set-Content -Path $keyPath -Value $publicKey -Encoding ascii
icacls.exe $keyPath /inheritance:r /grant "Administrators:F" /grant "SYSTEM:F"
```

For a non-administrator account, use `%USERPROFILE%\.ssh\authorized_keys` and grant only that user and SYSTEM. Verify the account name on Windows before choosing the path. Tailscale peer reachability alone is not SSH readiness: verify `tailscale ping <windows-peer>` and then connect with:

```bash
ssh -i ~/.ssh/windows-desktop-ed25519 \
  -o BatchMode=yes \
  -o IdentitiesOnly=yes \
  -o ConnectTimeout=10 \
  <windows-user>@<windows-tailnet-name> 'whoami; hostname'
```

The operator supplied `ipconfig /all` for this workstation. Later read-only verification confirmed that the Tailscale IPv4 `<tailscale-ipv4>` and Wi-Fi IPv4 `<lan-ipv4>` were unchanged. The self-elevating setup script is `scripts/remote-access/enable-windows-ssh-admin.ps1` in the `pi-herdr-orchestration` repository. After execution, `sshd` was `Running` with `Automatic` startup, TCP/22 listened on both `:::22` and `0.0.0.0:22`, the inbound `sshd` firewall rule was enabled, the inbound public key was present, and a fresh SSH login as `Ema-pc` succeeded. Windows SSH is `PASS` for that verified state; re-check the current addresses before each session because no fixed address is guaranteed.

Canonical sources: [Tailscale SSH](https://tailscale.com/docs/features/tailscale-ssh) and [Microsoft OpenSSH server configuration](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_server_configuration).

## Guest public-key installation

Confirm the current guest address from Proxmox:

```bash
ssh root@pve.example 'for id in 130 133 134; do printf "%s " "$id"; pct exec "$id" -- ip -4 -o addr show dev eth0; done'
```

Install a public key inside each Linux guest from a trusted terminal. Replace `PUBLIC_KEY` with one complete `ssh-ed25519 ...` line:

```bash
PUBLIC_KEY='ssh-ed25519 AAAA... operator'
for id in 130 133 134; do
  ssh root@pve.example "pct exec $id -- bash -c 'install -d -m 700 /root/.ssh; printf \"%s\\n\" \"$PUBLIC_KEY\" > /root/.ssh/authorized_keys; chmod 600 /root/.ssh/authorized_keys'"
done
```

Verify:

```bash
ssh root@pve.example 'for id in 130 133 134; do pct exec "$id" -- stat -c "%a %U %G" /root/.ssh/authorized_keys; done'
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

Keep host-specific aliases in the operator's `~/.ssh/config`, outside Git. Use `Host pve` for `root@pve.example` only if the operator has verified the host key fingerprint.
