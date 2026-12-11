# Master cheat sheet: SSH + Tailscale, every platform

One page to open first. Daily commands for reaching your machines over SSH and
Tailscale from Windows, Linux, macOS, Android, and iOS: how to open a
connection, generate a key, copy the public half, start and stop tunnels,
back up keys safely, and which open-source tools cover each platform.

This is the index and the short forms. The long forms, failure modes, and
evidence live in [SSH key access](ssh-key-access.md),
[Tailscale access](tailscale-access.md), and
[SSH forwarding and media transfer](ssh-forwarding-media.md). Placeholders:
`<USER>` is your account, `<HOST>` a hostname or IP, `<TAILSCALE_IP>` a
`100.x.y.z` tailnet address.

## The five rules

1. **One key per host, named for it** (`id_ed25519_<host>`), passphrase on,
   loaded into an agent once per boot/session. Never send a private key in
   chat, tickets, or email.
2. **`IdentitiesOnly yes` in every host block.** The client offers exactly the
   configured key; stray keys burn the server attempt budget and trigger
   passphrase prompts.
3. **A tunnel is up only when a listener answers.** Start it, then check the
   port (`Test-NetConnection`, `nc -z`, `ss -tln`). Exit code 0 is not proof.
4. **Bind forwards to loopback** (`127.0.0.1:` prefix) unless you mean to
   publish the port. Serve is tailnet-only; Funnel is the whole internet.
5. **Stop tunnels by exact PID**, never by broad process-name patterns.

## Which tool per platform (open source first)

| Platform | SSH client | Key agent / unlock-once | Notes |
|---|---|---|---|
| Windows | Built-in OpenSSH Client (`ssh -V`); Win32-OpenSSH MSI from PowerShell/Win32-OpenSSH when the capability is broken | OpenSSH Authentication Agent service (`ssh-agent`), `ssh-add` per boot | Server: Win32-OpenSSH `sshd`. `tailscale ssh` server is unsupported on Windows |
| Linux desktop | OpenSSH (stock) | `ssh-agent` or GNOME Keyring; `gpg-agent` SSH support as alternative | KeePassXC can feed the agent (client, not agent), GPL-3.0 |
| Linux headless/server | OpenSSH | `ssh-agent` via `eval`, or `gpg-agent` SSH support | `tailscale set --ssh` makes this host a Tailscale SSH server |
| macOS | Bundled OpenSSH | `ssh-agent` + Keychain (`ssh-add --apple-use-keychain`) | Add `UseKeychain yes`, `AddKeysToAgent yes` to config |
| Android | Termux + `pkg install openssh` (GPL/MIT stack) | Termux `ssh-agent` in the session | Server mode: `passwd`, then `sshd` listens on port 8022 |
| iOS | a-Shell (open source, `ssh`/`scp` on the local network) or iSH (open source, Alpine in a sandbox) | a-Shell keeps keys in its sandbox; import `.pub`/private via Files | No system-wide OpenSSH server on iOS; iOS is a client only here |

Honorable mentions, verdicts in [SSH key access](ssh-key-access.md#which-key-manager-per-os):
KeePassXC (vault feeding an agent, not an agent itself), PuTTY/Pageant
(Windows GUI fallback), `gpg-agent` (cannot pair with KeePassXC). KWallet is
not an SSH agent.

## Open a connection

```bash
ssh <USER>@<HOST>                 # plain login
ssh -p 2222 <USER>@<HOST>         # non-standard port
ssh -v <USER>@<HOST>              # debug ladder rung 3 (see below)
ssh -o BatchMode=yes <USER>@<HOST> hostname   # no prompts; exits fast on failure
```

Tailscale paths:

```bash
tailscale ping <peer>             # path type: direct / peer-relay / relay (DERP)
tailscale ssh <USER>@<linux-or-macos-host>   # Tailscale SSH server, no key files
ssh <USER>@<WINDOWS_TAILSCALE_IP>            # Windows peer: plain OpenSSH over tailnet
```

Windows PowerShell equivalents are identical (`ssh herdr hostname`).

## Generate a key (once per host, per device)

```bash
ssh-keygen -t ed25519 -C "<USER>@<host>" -f ~/.ssh/id_ed25519_<host>
ssh-keygen -lf ~/.ssh/id_ed25519_<host>.pub   # record this fingerprint
```

Windows: `ssh-keygen -t ed25519 -C "<USER>@herdr" -f "$env:USERPROFILE\.ssh\id_ed25519_herdr"`.
Set a passphrase; unlock once into the agent (Step 3 in
[SSH key access](ssh-key-access.md#step-3-load-the-key-into-the-agent-once)).
Empty passphrase only when disk encryption + single user + dedicated host key
all hold; then the file alone is the credential, treat it as such.

## Copy the public half to the server (never the private half)

Linux/macOS shortcut:

```bash
ssh-copy-id -i ~/.ssh/id_ed25519_<host>.pub '<USER>@<HOST>'
```

Manual form (identical result, works everywhere, one physical line):

```bash
ssh -i ~/.ssh/id_ed25519_<host> -o IdentitiesOnly=yes '<USER>@<HOST>' 'mkdir -p ~/.ssh && chmod 700 ~/.ssh'
cat ~/.ssh/id_ed25519_<host>.pub | ssh -i ~/.ssh/id_ed25519_<host> -o IdentitiesOnly=yes '<USER>@<HOST>' 'cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys'
```

Windows client variant and the `administrators_authorized_keys` trap for
admin accounts: [SSH key access, Steps 4 and 7](ssh-key-access.md#step-4-install-the-public-key-on-the-server).

Verify server-side, then test a silent login:

```bash
ssh -i ~/.ssh/id_ed25519_<host> -o IdentitiesOnly=yes '<USER>@<HOST>' 'stat -c "%a %U %n" ~/.ssh ~/.ssh/authorized_keys; wc -l < ~/.ssh/authorized_keys'
ssh -o BatchMode=yes <USER>@<HOST> hostname
```

Android/Termux as client: same commands inside Termux (`pkg install openssh`
first). Android as server: `sshd` on port 8022, install keys with
`ssh-copy-id -p 8022` from the client.

## Config file (the eleven-forward template)

`~/.ssh/config` (Linux/macOS/Termux/a-Shell), `%USERPROFILE%\.ssh\config`
(Windows). Full annotated block: [SSH key access, Step 5](ssh-key-access.md#step-5-client-config-with-all-eleven-forwards).
Check what the client resolved before blaming the server:

```bash
ssh -G <host> | grep -E '^(hostname|user|identityfile|identitiesonly|localforward) '
```

## Tunnels in one screen

| Direction | Flag | Listener | Carries to | Typical use |
|---|---|---|---|---|
| Local | `-L 127.0.0.1:3002:127.0.0.1:3002` | client loopback | target as the server sees it | eleven herdr UIs from the Windows browser |
| Remote | `-R 127.0.0.1:2223:127.0.0.1:22` | server loopback | target as the client sees it | reach the Windows PC from herdr with no inbound rule |
| Dynamic | `-D 127.0.0.1:1080` | client loopback SOCKS | any target via server | per-app proxy; see [forwarding doc](ssh-forwarding-media.md) |

```bash
ssh -fN <host>                                # background, no remote command
ssh -fN -L 127.0.0.1:2222:127.0.0.1:22 <USER>@<HOST>
ssh -fN -R 127.0.0.1:2223:127.0.0.1:22 <USER>@<HOST>
```

Windows detached start (prompt returns immediately):

```powershell
Start-Process ssh -ArgumentList '-fN','herdr' -WindowStyle Hidden
```

Verify and stop:

```bash
for p in 3002 3010 7080 8000 8001 8765 8787 9010 11235 54545 51121; do nc -z 127.0.0.1 $p && echo "$p open" || echo "$p closed"; done
pgrep -af 'ssh -fN <host>'   # list, then kill the one PID you identified
```

```powershell
@(3002,3010,7080,8000,8001,8765,8787,9010,11235,54545,51121) | ForEach-Object { "$_ : $(Test-NetConnection 127.0.0.1 -Port $_ -InformationLevel Quiet -WarningAction SilentlyContinue)" }
$owner = (Get-NetTCPConnection -LocalPort 3002 -State Listen).OwningProcess
Stop-Process -Id $owner
```

## Tailscale publishing: Serve, Funnel, Services, relays, routes

Expanded reference: [Tailscale access](tailscale-access.md). Short forms:

```bash
tailscale serve --bg --https=443 http://127.0.0.1:6080   # tailnet-only HTTPS, one port per UI
tailscale funnel 3000                                    # PUBLIC internet HTTPS (ports 443/8443/10000, beta)
tailscale serve status                                   # what is published right now
tailscale netcheck                                       # NAT type, DERP latency, direct-path hints
tailscale status                                         # per-peer path: direct / peer-relay / relay
```

| Feature | Reachable from | Use when |
|---|---|---|
| Serve | tailnet devices only | one host, one UI per HTTPS port |
| Funnel | the whole internet | deliberate public exposure; HTTPS + `nodeAttrs` grant required |
| Services | tailnet, stable name | name must outlive the host; needs tag + console definition + grant |
| Peer relay | tailnet (fallback path) | direct UDP fails; another tailnet device relays |
| DERP relay | tailnet (last-resort path) | no direct or peer-relay path; slower, always available |
| Subnet router | tailnet → a LAN segment | reach 192.168.x.x devices with no Tailscale: `tailscale set --advertise-routes=192.168.1.0/24`, approve in console |
| Exit node | tailnet → internet egress | route a client's traffic through a chosen host: `--advertise-exit-node`, approve, then `--exit-node=<ip>` on the client |

## Back up keys (encrypted, offline, tested)

Private keys are credentials. Back them up encrypted, never plain, never in a
chat or ticket:

1. Keep each key passphrase-protected, in the agent at runtime.
2. Keep a KeePassXC vault (`.kdbx`) holding key copies or managing them via
   its SSH-agent integration; back up the `.kdbx` itself. If you use a
   KeePassXC key file, store it separately from the database.
3. Encrypt off-device backups with a dedicated `age` identity (separate from
   SSH keys), multiple recipients allowed:

```bash
mkdir -m 700 ~/.config/age
age-keygen -o ~/.config/age/backup.agekey
chmod 600 ~/.config/age/backup.agekey
age-keygen -y ~/.config/age/backup.agekey > ~/.config/age/backup.recipient
tar -C "$HOME" -czf - .ssh/id_ed25519_<host> .ssh/id_ed25519_<host>.pub .ssh/config \
  | age -r "$(cat ~/.config/age/backup.recipient)" -o ~/ssh-backup-$(date +%F).tar.gz.age
age -r "$(cat ~/.config/age/backup.recipient)" -o ~/passwords-$(date +%F).kdbx.age ~/passwords.kdbx
```

Restore (then fix modes — Windows ACLs per Step 7 instead):

```bash
age -d -i ~/.config/age/backup.agekey ssh-backup.tar.gz.age | tar -xz -C "$HOME"
chmod 700 ~/.ssh; chmod 600 ~/.ssh/id_ed25519_<host> ~/.ssh/config; chmod 644 ~/.ssh/id_ed25519_<host>.pub
```

Test one restore on a second device before you need it. Keep at least one
offline copy of the age identity, the `.kdbx`, and these recovery notes.

## Revoke a key

1. Remove its line from the server `authorized_keys` (on Windows admin
   accounts: `C:\ProgramData\ssh\administrators_authorized_keys`).
2. Remove it from every agent (`ssh-add -d <keyfile>`), delete local copies
   (private file first), and remove its backup copies or re-encrypt.
3. Rotate: generate a replacement, install, verify silent login, then revoke
   the old one. Order matters; revoke last.

## Debug ladder (stop at the first rung that disagrees)

1. `ssh -G <host>` — what the client resolved.
2. `ssh-add -l` — what the agent holds.
3. `ssh -v <host>` — what was offered and answered.
4. Server-side `stat`/`wc -l` on `~/.ssh` and `authorized_keys`.
5. Listener check (`ss -tln`, `Test-NetConnection`) — the port, not the exit code.

Full symptom table: [SSH key access, Troubleshooting](ssh-key-access.md#troubleshooting).

## Verification status

| Item | Status | Evidence |
|---|---|---|
| Windows office PC: `sshd` inbound, key login, outbound `ssh herdr`, `-L` and `-R` proofs | PASS (live, 2026-12-11) | See Verification status in [SSH key access](ssh-key-access.md#verification-status) |
| `tailscale ssh` server on Windows | NOT APPLICABLE | `tailscale set --ssh` answers unsupported on Windows; Linux/macOS only |
| Serve per port on herdr | PASS (operator-run) | [Tailscale access](tailscale-access.md) examples against live host |
| Funnel, subnet router, exit node on this tailnet | NOT RUN here | Commands quoted from vendor docs (Sources below); set up deliberately, not by accident |
| Android Termux / iOS a-Shell flows | NOT RUN | No device available in this session; built from cited upstream docs |

## Sources

Retrieved 2026-12-11 unless noted as local checks.

1. Tailscale docs: SSH (<https://tailscale.com/docs/features/tailscale-ssh>),
   Serve/Funnel/Services (<https://tailscale.com/docs/features/tailscale-funnel>),
   connection types and peer relays (<https://tailscale.com/docs/reference/connection-types>,
   <https://tailscale.com/docs/features/peer-relay>), subnet routers
   (<https://tailscale.com/docs/features/subnet-routers/how-to/setup>), exit nodes
   (<https://tailscale.com/docs/features/exit-nodes/how-to/setup>).
2. Microsoft Learn, OpenSSH for Windows (client, server, key management):
   <https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_keymanagement>,
   <https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_install_firstuse>
3. OpenSSH manuals: `ssh(1)`, `ssh_config(5)`, `ssh-keygen(1)`, `ssh-copy-id(1)`:
   <https://man.openbsd.org/ssh.1>, <https://man.openbsd.org/ssh_config.5>
4. Termux packages (OpenSSH build, port 8022): <https://github.com/termux/termux-packages>
5. KeePassXC User Guide (SSH agent integration, database backup):
   <https://keepassxc.org/docs/KeePassXC_UserGuide>
6. age encryption tool (dedicated backup identities): <https://github.com/FiloSottile/age>
7. Local live checks 2026-12-11: office Windows PC `sshd` 10.4, inbound/outbound
   SSH, `-L`/`-R` proofs, eleven listeners on herdr. Details in
   [SSH key access](ssh-key-access.md#verification-status).
