# Master cheat sheet: SSH + Tailscale, every platform

Start here. This page answers, in order: what is this, when do I use it, and
what do I type. No prior SSH or Tailscale knowledge assumed.

Long forms, failure modes, and live evidence live in
[SSH key access](ssh-key-access.md), [Tailscale access](tailscale-access.md),
and [SSH forwarding and media transfer](ssh-forwarding-media.md).
Placeholders: `<USER>` is your account name, `<HOST>` a hostname or IP,
`<TAILSCALE_IP>` a `100.x.y.z` tailnet address.

## First: what these words mean

| Word | Plain meaning | Analogy |
|---|---|---|
| SSH | a secure remote terminal: you type on another machine as if sitting there | a locked door with a key |
| key (.pub / private) | your credential pair. The public half goes on the server; the private half never leaves your device | a padlock (public) you install, and the only key (private) you keep |
| agent | a small program that remembers the unlocked key for the session, so you type the passphrase once | a keyholder who unlocks for you |
| tunnel / forward (`-L`/`-R`/`-D`) | SSH carries traffic for some other program (a web UI, a port) inside the SSH connection | a private side-road inside the main road |
| Tailscale | a private network that joins your devices anywhere, so they can reach each other by name/IP as if on one LAN | a private phone book that also routes the calls |
| Serve | "publish this web page to my other devices only" | a noticeboard inside the office |
| Funnel | "publish this web page to the whole internet" | the same noticeboard on the street |
| relay (DERP / peer) | when devices cannot talk directly, a middleman forwards the encrypted traffic | a courier who carries sealed envelopes |

## The five rules (memorize these)

1. **One key per machine you connect to, named for it** (`id_ed25519_<host>`).
   Private half stays on your device. Never send it in chat, email, or tickets.
2. **Type the passphrase once into the agent.** After that, logins are silent.
3. **A tunnel works only when the port answers.** After starting it, check the
   port. A quiet command with exit code 0 is not proof it works.
4. **Keep forwards on your own machine only** (`127.0.0.1:` before the port),
   unless you deliberately want to publish something. Serve = your devices
   only. Funnel = the whole internet.
5. **To stop a tunnel, stop its exact process number (PID).** Never kill by
   process name in bulk.

## Which program do I use on my device? (open source)

| My device | I type SSH in | I unlock my key once with | I connect TO it with |
|---|---|---|---|
| Windows | PowerShell (built-in OpenSSH) | `ssh-agent` service, then `ssh-add` | Win32-OpenSSH server (`sshd`); no Tailscale SSH server exists on Windows |
| Linux desktop | terminal (OpenSSH built in) | `ssh-agent` or GNOME Keyring | OpenSSH server; or `tailscale set --ssh` for keyless Tailscale SSH |
| Linux server (headless) | a terminal anywhere | `ssh-agent` via `eval`, or `gpg-agent` | same as above |
| macOS | Terminal (OpenSSH built in) | `ssh-agent` + Keychain | OpenSSH server, or `tailscale set --ssh` |
| Android phone | Termux app, then `pkg install openssh` | `ssh-agent` inside Termux | Termux `sshd` on port 8022, after `passwd` |
| iPhone/iPad | a-Shell app (open source) | a-Shell keeps keys in its own storage | iOS has no SSH server here; phone is a client only |

Also useful: KeePassXC (a vault that hands keys to the agent; it is not the
agent itself), PuTTY/Pageant on Windows (old GUI fallback). KWallet does not
do SSH keys. Verdicts and details: [SSH key access](ssh-key-access.md#which-key-manager-per-os).

## Step 1: log in to another machine (just type this)

```bash
ssh <USER>@<HOST>
```

That is the whole action. If it asks for a password, your key is not installed
yet (Step 3) or not unlocked (Step 2). To test without any prompt ever:

```bash
ssh -o BatchMode=yes <USER>@<HOST> hostname
```

Printed hostname = success. Instant `Permission denied` = key problem, see
[Troubleshooting](ssh-key-access.md#troubleshooting). Add `-v` before the host
(`ssh -v <USER>@<HOST>`) when you need to see what the client offered.

Tailscale ways to reach a machine, same idea:

```bash
tailscale ping <peer>                              # how good is the path to that device?
tailscale ssh <USER>@<linux-or-macos-host>         # Linux/macOS only, no key files needed
ssh <USER>@<WINDOWS_TAILSCALE_IP>                  # to a Windows PC: normal SSH over Tailscale
```

## Step 2: make your key once per machine, unlock it once

Generate (once, per target machine, on your device):

```bash
ssh-keygen -t ed25519 -C "<USER>@<host>" -f ~/.ssh/id_ed25519_<host>
ssh-keygen -lf ~/.ssh/id_ed25519_<host>.pub
```

Windows version of the same command:
`ssh-keygen -t ed25519 -C "<USER>@herdr" -f "$env:USERPROFILE\.ssh\id_ed25519_herdr"`.
It asks for a passphrase: set one. Write down the fingerprint line
`SHA256:...` from the second command; you will recognize your key later.

Unlock it into the agent (once per boot/session; per-OS commands in
[SSH key access, Step 3](ssh-key-access.md#step-3-load-the-key-into-the-agent-once)):
`ssh-add <keyfile>`, then `ssh-add -l` must list the fingerprint. From now on
logins are silent.

## Step 3: give the PUBLIC half to the server

Only the `.pub` file travels. Shortcut on Linux/macOS/Termux:

```bash
ssh-copy-id -i ~/.ssh/id_ed25519_<host>.pub '<USER>@<HOST>'
```

Manual form (works the same everywhere; keep each command on ONE line):

```bash
ssh -i ~/.ssh/id_ed25519_<host> -o IdentitiesOnly=yes '<USER>@<HOST>' 'mkdir -p ~/.ssh && chmod 700 ~/.ssh'
cat ~/.ssh/id_ed25519_<host>.pub | ssh -i ~/.ssh/id_ed25519_<host> -o IdentitiesOnly=yes '<USER>@<HOST>' 'cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys'
```

Windows client variant, plus the admin-account trap (`administrators_authorized_keys`):
[SSH key access, Steps 4 and 7](ssh-key-access.md#step-4-install-the-public-key-on-the-server).

Then prove it: `ssh -o BatchMode=yes <USER>@<HOST> hostname` prints the name
with no prompt. Android as server: `sshd` on port 8022, install from the
client with `ssh-copy-id -p 8022`.

## Step 4: save shortcuts in the config file

One block per machine: which address, which user, which key, which tunnels to
open every time. Full annotated block:
[SSH key access, Step 5](ssh-key-access.md#step-5-client-config-with-all-eleven-forwards).
Verify what your machine actually understood before debugging the server:

```bash
ssh -G <host> | grep -E '^(hostname|user|identityfile|identitiesonly|localforward) '
```

## Step 5: tunnels (carry a web page or port inside SSH)

What it is: you ask SSH, on your normal connection, to also carry traffic for
one extra port, in one of three directions.

| Flag | Plain meaning | Example use |
|---|---|---|
| `-L` | "traffic arriving on MY machine goes out FROM the server" | open the server's web UIs in my browser here |
| `-R` | "traffic arriving on the SERVER goes out from MY machine" | reach my PC from the server, with no inbound holes |
| `-D` | "be my proxy: carry anything I point at you" | one app uses the server as its exit; see [forwarding doc](ssh-forwarding-media.md) |

Start, always in this order: start → check the port → use it → stop by PID.

```bash
ssh -fN <host>                                       # all tunnels from its config block
ssh -fN -L 127.0.0.1:2222:127.0.0.1:22 <USER>@<HOST>  # one-off -L
ssh -fN -R 127.0.0.1:2223:127.0.0.1:22 <USER>@<HOST>  # one-off -R
```

Windows detached start (prompt comes back at once):

```powershell
Start-Process ssh -ArgumentList '-fN','herdr' -WindowStyle Hidden
```

Check, then stop the exact PID:

```bash
for p in 3002 3010 7080 8000 8001 8765 8787 9010 11235 54545 51121; do nc -z 127.0.0.1 $p && echo "$p open" || echo "$p closed"; done
pgrep -af 'ssh -fN <host>'
kill <PID>
```

```powershell
@(3002,3010,7080,8000,8001,8765,8787,9010,11235,54545,51121) | ForEach-Object { "$_ : $(Test-NetConnection 127.0.0.1 -Port $_ -InformationLevel Quiet -WarningAction SilentlyContinue)" }
$owner = (Get-NetTCPConnection -LocalPort 3002 -State Listen).OwningProcess
Stop-Process -Id $owner
```

## Step 6: publish a web page with Tailscale (Serve, Funnel, Services)

What each one means, and when:

| You want | Use | Who can open it |
|---|---|---|
| my own other devices open this page | Serve | only devices in my tailnet |
| anyone on the internet opens this page | Funnel | everybody; deliberate, one page at a time |
| the address stays the same even if I replace the machine | Services | tailnet; needs setup in the admin console first |

```bash
tailscale serve --bg --https=443 http://127.0.0.1:6080   # Serve: one such line per page
tailscale funnel 3000                                    # Funnel: public, ports 443/8443/10000 only
tailscale serve status                                   # what is published right now
tailscale funnel status
```

`--bg` keeps the publishing after restarts. `off` removes it (there is no
"pause"). Full reference, including the one-port-per-page rule:
[Tailscale access](tailscale-access.md).

## Step 7: when devices cannot talk directly (relays, subnet, exit node)

What it is: two devices try, in order, (1) talking directly, (2) asking a
third device of mine to relay, (3) using Tailscale's DERP relay servers. The
traffic stays encrypted end-to-end either way; only speed changes. Check with:

```bash
tailscale netcheck     # my NAT type and which relays are near
tailscale ping <peer>  # the path actually in use right now
tailscale status       # per device: direct / peer-relay / relay
```

Observed here (2026-12-11): office PC is DERP-only, about 68 ms. That works;
it is not a fault. Only optimize if a specific thing is too slow.

Two deliberate setups (not defaults; each needs approval in the admin console):

```bash
# reach a whole LAN segment (e.g. devices on <lan-subnet>) through one host:
sudo sysctl -w net.ipv4.ip_forward=1 net.ipv6.conf.all.forwarding=1
sudo tailscale set --advertise-routes=<lan-subnet>
sudo tailscale set --accept-routes          # on the client

# send my internet traffic out through a chosen device:
sudo tailscale set --advertise-exit-node
sudo tailscale set --exit-node=<exit-node-tailscale-ip> --exit-node-allow-lan-access=true
```

## Step 8: back up your keys (encrypted, offline, tested once)

Your private keys are passwords. Back them up encrypted, on paper-thin
devices too, never plain and never in a chat:

1. Keys stay passphrase-protected; the agent holds them unlocked at runtime.
2. Put copies in a KeePassXC vault (`.kdbx`) and back up that one file. If the
   vault uses a key file, store the key file separately from the vault.
3. Encrypt off-device backups with a separate `age` identity:

```bash
mkdir -m 700 ~/.config/age
age-keygen -o ~/.config/age/backup.agekey
chmod 600 ~/.config/age/backup.agekey
age-keygen -y ~/.config/age/backup.agekey > ~/.config/age/backup.recipient
tar -C "$HOME" -czf - .ssh/id_ed25519_<host> .ssh/id_ed25519_<host>.pub .ssh/config \
  | age -r "$(cat ~/.config/age/backup.recipient)" -o ~/ssh-backup-$(date +%F).tar.gz.age
age -r "$(cat ~/.config/age/backup.recipient)" -o ~/passwords-$(date +%F).kdbx.age ~/passwords.kdbx
```

Restore, then re-apply file permissions (Windows: the ACL step in Step 7 of
[SSH key access](ssh-key-access.md#step-7-windows-as-a-server-inbound-and-remoteforward)):

```bash
age -d -i ~/.config/age/backup.agekey ssh-backup.tar.gz.age | tar -xz -C "$HOME"
chmod 700 ~/.ssh; chmod 600 ~/.ssh/id_ed25519_<host> ~/.ssh/config; chmod 644 ~/.ssh/id_ed25519_<host>.pub
```

Do one test restore on a second device before you need it.

## Step 9: revoke a key (you think it leaked, or the device is gone)

In this order, revoke last:

1. Generate/install a replacement key; prove silent login with it.
2. Remove the old key's line from the server `authorized_keys` (Windows admin
   accounts: `C:\ProgramData\ssh\administrators_authorized_keys`).
3. Remove it from agents (`ssh-add -d <keyfile>`), delete local and backup copies.

## When something does not work: the 5 checks, in order

1. `ssh -G <host>` — what did my machine understand?
2. `ssh-add -l` — is my key unlocked in the agent?
3. `ssh -v <host>` — what did I offer, what did the server answer?
4. On the server: `stat` on `~/.ssh` and `authorized_keys` (700 / 600, right owner).
5. Is the port actually listening? (`ss -tln`, `Test-NetConnection`) — the
   port is the truth, not the exit code.

Stop at the first check that disagrees with this page. Full symptom table:
[SSH key access, Troubleshooting](ssh-key-access.md#troubleshooting).

## What has actually been tested (live, 2026-12-11)

| Item | Result |
|---|---|
| Office Windows PC: server login in, login out to herdr, tunnels `-L` and `-R` both ways | PASS, live today |
| `tailscale ssh` as a server on Windows | does not exist; Linux/macOS only |
| Serve (one port per page) on herdr | PASS, operator-run |
| Funnel, subnet router, exit node on this tailnet | not set up; commands above are from vendor docs, set up deliberately |
| Android Termux / iOS a-Shell | not tested (no device at hand); from upstream docs |

Details and evidence: [SSH key access, Verification status](ssh-key-access.md#verification-status).

## Sources

Retrieved 2026-12-11 unless noted as local checks.

1. Tailscale docs: SSH (<https://tailscale.com/docs/features/tailscale-ssh>),
   Funnel (<https://tailscale.com/docs/features/tailscale-funnel>), connection
   types (<https://tailscale.com/docs/reference/connection-types>), peer relays
   (<https://tailscale.com/docs/features/peer-relay>), subnet routers
   (<https://tailscale.com/docs/features/subnet-routers/how-to/setup>), exit nodes
   (<https://tailscale.com/docs/features/exit-nodes/how-to/setup>).
2. Microsoft Learn, OpenSSH for Windows:
   <https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_keymanagement>,
   <https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_install_firstuse>
3. OpenSSH manuals: <https://man.openbsd.org/ssh.1>, <https://man.openbsd.org/ssh_config.5>
4. Termux packages (OpenSSH, port 8022): <https://github.com/termux/termux-packages>
5. KeePassXC User Guide: <https://keepassxc.org/docs/KeePassXC_UserGuide>
6. age: <https://github.com/FiloSottile/age>
7. Local live checks 2026-12-11: office Windows PC `sshd` 10.4, inbound/outbound
   SSH, `-L`/`-R` proofs, eleven listeners on herdr.
