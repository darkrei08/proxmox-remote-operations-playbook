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
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@pve.example 'pvesm list <storage> --content iso'
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@pve.example 'qm config <windows-test-vmid>'
```

Guest examples:

```bash
ssh -o BatchMode=yes -o IdentitiesOnly=yes root@pve.example \
  'pct exec <test-vmid> -- ip -4 -o addr show dev eth0'

ssh -o BatchMode=yes -o IdentitiesOnly=yes root@pve.example \
  'qm guest exec <windows-test-vmid> -- ipconfig'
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

Re-verified on the office PC (`DESKTOP-VI6RC2T`, Tailscale `100.95.231.124`) on 2026-12-12: `administrators_authorized_keys` holds three one-line keys — `root@herdr` (`SHA256:jNTdqA9SV+AyYVrBEBtTAgKDi4P55bvx/Ijd4Yru4l8`, pre-existing, private half not on herdr), `root@herdr-to-windows` (`SHA256:5ZqCnHPB+hl6rM7UDfVFaXEhkTQ+6LDboRcF0jtUNw0`, herdr `~/.ssh/id_ed25519_to_windows`), and `darkrei08@gmail.com` (`SHA256:02ediBG3o2i8gImcH6kRC8hPpSRwHiuBg6N0kohnw/k`, herdr `~/.ssh/herdr-home`). The `windows-desktop-tailscale` fingerprint above matches none of these lines and `~/.ssh/windows-desktop-ed25519` is absent on herdr; use the two herdr keys. ACL verified 2026-12-12: only `NT AUTHORITY\SYSTEM:(F)` and `BUILTIN\Administrators:(F)`.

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

Caution (verified 2026-12-12): `Set-Content` replaces the whole file — when keys already exist, append or repair instead of overwriting, then run `Get-Content $keyPath` and confirm exactly one line per key (a key split across two lines is not a valid key line). Run this in an elevated PowerShell: a non-elevated session of an Administrators member still gets `Access denied`. No `sshd` restart is required for file-content or ACL-only changes; the file is read at each login.

For a non-administrator account, use `%USERPROFILE%\.ssh\authorized_keys` and grant only that user and SYSTEM. Verify the account name on Windows before choosing the path. Tailscale peer reachability alone is not SSH readiness: verify `tailscale ping <windows-peer>` and then connect with:

```bash
ssh -i ~/.ssh/windows-desktop-ed25519 \
  -o BatchMode=yes \
  -o IdentitiesOnly=yes \
  -o ConnectTimeout=10 \
  <windows-user>@<windows-tailnet-name> 'whoami; hostname'
```

Verified concrete form for the office PC (2026-12-12, exit `0` with either herdr key):

```bash
ssh -i ~/.ssh/herdr-home -o IdentitiesOnly=yes -o BatchMode=yes Admin@100.95.231.124 'whoami & hostname'
# desktop-vi6rc2t\admin / DESKTOP-VI6RC2T
```

The operator supplied `ipconfig /all` for this workstation. Later read-only verification confirmed that the Tailscale IPv4 `<tailscale-ipv4>` and Wi-Fi IPv4 `<lan-ipv4>` were unchanged. The self-elevating setup script is `scripts/remote-access/enable-windows-ssh-admin.ps1` in the `pi-herdr-orchestration` repository. After execution, `sshd` was `Running` with `Automatic` startup, TCP/22 listened on both `:::22` and `0.0.0.0:22`, the inbound `sshd` firewall rule was enabled, the inbound public key was present, and a fresh SSH login as `Ema-pc` succeeded. Windows SSH is `PASS` for that verified state; re-check the current addresses before each session because no fixed address is guaranteed.

Canonical sources: [Tailscale SSH](https://tailscale.com/docs/features/tailscale-ssh) and [Microsoft OpenSSH server configuration](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_server_configuration).

## Guest public-key installation

Confirm the current guest address from Proxmox:

```bash
ssh root@pve.example 'for id in <test-vmid-1> <test-vmid-2> <test-vmid-3>; do printf "%s " "$id"; pct exec "$id" -- ip -4 -o addr show dev eth0; done'
```

Install a public key inside each Linux guest from a trusted terminal. Replace `PUBLIC_KEY` with one complete `ssh-ed25519 ...` line:

```bash
PUBLIC_KEY='ssh-ed25519 AAAA... operator'
for id in <test-vmid-1> <test-vmid-2> <test-vmid-3>; do
  ssh root@pve.example "pct exec $id -- bash -c 'install -d -m 700 /root/.ssh; printf \"%s\\n\" \"$PUBLIC_KEY\" > /root/.ssh/authorized_keys; chmod 600 /root/.ssh/authorized_keys'"
done
```

Verify:

```bash
ssh root@pve.example 'for id in <test-vmid-1> <test-vmid-2> <test-vmid-3>; do pct exec "$id" -- stat -c "%a %U %G" /root/.ssh/authorized_keys; done'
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

## SSH recovery runbook

This is a documentation-only recovery procedure. The commands below are examples for a separately approved operations task; this documentation change did not execute them against Proxmox or a guest.

### Historical evidence

- A non-destructive TCP probe to the redacted Proxmox address on port 22 returned `Connection refused` (`nc` exit `1`).
- A direct SSH attempt also failed at the TCP layer, before authentication.
- Those observations do not prove the current service, firewall, host identity, or guest state.
- Prefer `qm guest exec` for one-off guest inspection before enabling direct Windows SSH.

### Decision boundary

| Need | Use | Do not use |
|---|---|---|
| Reach the Proxmox host shell now | Authenticated Proxmox web console (Node → Shell), IPMI/KVM, or physical console | An unsupported REST endpoint that claims to run arbitrary host commands |
| Diagnose SSH reachability | `nc`, `ssh -vvv`, then `systemctl`, `ss`, `pve-firewall status` from a host shell | Key rotation as the first response to `Connection refused` |
| Install a root public key | `scripts/proxmox/install-proxmox-public-key.sh` after service recovery | Ad-hoc multiline `PUB` commands or pasted private keys |
| Run one command in VM <windows-test-vmid> | `qm guest exec` through QEMU Guest Agent | Direct SSH until Windows `sshd` is proven running |
| Direct SSH into Windows guest | Windows OpenSSH Server plus the correct `authorized_keys` path and ACL | Guest Agent as a substitute for `sshd` |

### Step-by-step recovery

1. **Confirm the transport failure.** Replace `<PVE_HOST>` with the host value already documented in this repository.

   ```bash
   nc -vz <PVE_HOST> 22
   ssh -vvv -o ConnectTimeout=5 root@<PVE_HOST>
   ```

   `Connection refused` is a transport/service state, not a key rejection. A `Permission denied` result would mean `sshd` is listening and key installation becomes relevant. The repository's [remote-access troubleshooting](../remote-access/troubleshooting.md) uses the same distinction and checks the listener before changing credentials.

2. **Enter the host through an approved console.** Use the authenticated Proxmox web console (Node → Shell) or IPMI/KVM. The web shell uses `termproxy` or the older `vncshell` WebSocket flow and requires `Sys.Console`; it is not a generic API command endpoint. The [Proxmox VE Administration Guide](https://pve.proxmox.com/pve-docs/pve-admin-guide.pdf) is the canonical reference for the console and firewall UI; its PDF fetch is recorded as unavailable in the source ledger.

3. **Inspect SSH on the host.**

   The following host changes are examples for an approved operations task. Confirm the management source, console access, and rollback path before applying them.

   ```bash
   systemctl status ssh
   systemctl is-enabled ssh
   ss -ltnp | grep -E ':(22|2222)\b'
   journalctl -u ssh --no-pager -n 100
   sshd -t
   pve-firewall status
   ```

   If `sshd` is absent or stopped, install/enable it; if a non-default port is present, update the client config rather than assuming port 22.

   ```bash
   apt update
   apt install -y openssh-server
   systemctl enable --now ssh
   ```

   If Proxmox firewall is enabled, add an explicit management-source rule in `/etc/pve/nodes/<NODE>/host.fw`, then reload the firewall. Restrict the source to the operator host, never `0.0.0.0/0`.

4. **Install the root public key with the repository script.**

   ```bash
   PROXMOX_HOST=<PVE_HOST> scripts/proxmox/install-proxmox-public-key.sh <PUBLIC_KEY_FILE>
   ```

   The script validates the key with `ssh-keygen -lf -`, uses `BatchMode=yes`, `IdentitiesOnly=yes`, and `ConnectTimeout=10`, and accepts the canonical Proxmox `authorized_keys` backend. Do not unlink `/root/.ssh/authorized_keys` or `chmod` the symlink. Expected result: `key_status=present` or `key_status=added`.

5. **Verify non-destructively from the Linux host.**

   ```bash
   ssh -i <PRIVATE_KEY_FILE> \
     -o BatchMode=yes \
     -o IdentitiesOnly=yes \
     -o ConnectTimeout=10 \
     root@<PVE_HOST> 'hostname; pveversion | head -1; qm status <windows-test-vmid>'
   ```

   Record the exact command, exit code, hostname, and version. Do not mark SSH as fixed from a key-install message alone.

6. **Reach the Windows guest through QEMU Guest Agent first.**

   ```bash
   ssh root@<PVE_HOST> 'qm agent <windows-test-vmid> ping'
   ssh root@<PVE_HOST> "qm guest exec <windows-test-vmid> --synchronous 1 --timeout 60 -- \
     'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe' \
     -NoProfile -NonInteractive -Command 'Write-Output OK'"
   ```

   `qm guest exec` executes via the guest agent and does not require Windows `sshd`. The command semantics are defined in [Proxmox `qm(1)`](https://pve.proxmox.com/pve-docs/qm.1.html) and its [generated synopsis](https://raw.githubusercontent.com/proxmox/pve-docs/master/generated/qm.1-synopsis.adoc); the ping and enablement check are documented in [QEMU Guest Agent](https://pve.proxmox.com/wiki/Qemu-guest-agent). If `qm agent <windows-test-vmid> ping` fails, enable and start the guest agent before using this path.

7. **Add direct Windows SSH only if required.** In elevated Windows PowerShell, install and start the server, then place the public key in the correct file. Microsoft documents the service and firewall setup in [Get started with OpenSSH Server for Windows](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_install_firstuse) and the path/ACL rules in [OpenSSH Server configuration](https://learn.microsoft.com/en-us/windows-server/administration/OpenSSH/openssh-server-configuration):

   ```powershell
   Add-WindowsCapability -Online -Name ('OpenSSH.Server~~~~0.0.1.' + '0')
   Start-Service sshd
   Set-Service -Name sshd -StartupType Automatic
   Get-Service sshd
   Get-NetTCPConnection -LocalPort 22 -State Listen
   ```

   Standard users use `%USERPROFILE%\.ssh\authorized_keys`. Users in the local Administrators group use `C:\ProgramData\ssh\administrators_authorized_keys`, restricted to `SYSTEM` and `BUILTIN\Administrators`. Verify the account group before choosing the path; do not infer the file location from a successful service start.

8. **Verify Windows SSH from Linux.**

   ```bash
   ssh -i <WINDOWS_PRIVATE_KEY_FILE> \
     -o BatchMode=yes \
     -o IdentitiesOnly=yes \
     -o ConnectTimeout=10 \
     <windows-user>@<WINDOWS_GUEST> 'whoami; hostname'
   ```

   If only the Proxmox host can route to the guest, use it as a jump host with `ssh -J root@<PVE_HOST> ...` after host SSH is restored.

### Risks and checkpoints

- Enabling root SSH increases exposure. If root SSH is approved, require key-only login and a source-restricted firewall rule.
- Never paste private keys into chat, Git, BrowserOS profiles, crawler containers, or Proxmox tickets.
- Do not disable UAC or Windows security controls to shorten the setup; accept the specific authorized prompt instead.
- `qm guest exec` output is Base64 when fetched through the API; decode only bounded output.
- A wrapped or multiline public key must be rejected, not repaired by guesswork.
- Checkpoint after step 3: service and listening port observed. After step 4: installer reports `present`/`added`. After step 5: remote command returns real host output. After step 6: guest agent ping succeeds. After step 8: `whoami` returns the expected account.

### Source references

- [Proxmox `qm(1)`](https://pve.proxmox.com/pve-docs/qm.1.html) for guest-agent execution and status checks.
- [Proxmox QEMU Guest Agent](https://pve.proxmox.com/wiki/Qemu-guest-agent) for agent enablement and `qm agent <vmid> ping`.
- [Microsoft OpenSSH Server installation](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_install_firstuse) for service and firewall setup.
- [Microsoft OpenSSH Server configuration](https://learn.microsoft.com/en-us/windows-server/administration/OpenSSH/openssh-server-configuration) for key paths and ACLs.

Not verified in this session: current `sshd` state on Proxmox, current firewall rules, host-key fingerprint beyond the value already recorded above, QEMU Guest Agent state in VM <windows-test-vmid>, Windows `sshd` state in VM <windows-test-vmid>, and whether the web console/Node Shell session is still authenticated.
