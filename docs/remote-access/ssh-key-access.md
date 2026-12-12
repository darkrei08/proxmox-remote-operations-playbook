# SSH key access and local tunnels

Clean-slate SSH key setup for one headless Linux host (`herdr`), from Windows,
Linux, or macOS: retire a broken key pair, generate a new Ed25519 key, unlock it
into an agent exactly once, install the public half on the server, and tunnel
eleven local ports with one `ssh -fN herdr`.

This procedure exists because of three observed failures on a real Windows PC:

1. The existing `id_ed25519` had a passphrase, no agent was loaded, so `ssh`
   prompted `Enter passphrase` three times and then failed with
   `Permission denied (publickey,password)`.
2. The remote install command was wrapped across lines inside PowerShell
   quoting, so the server ran `mkdir` with no operand and then tried to execute
   `/root/.ssh` as a command (`bash: line 2: /root/.ssh: Is a directory`).
3. A PowerShell here-string never closed, because its closing delimiter was
   indented instead of starting in column 1.

Everything below is written so none of those three can recur silently. Placeholders:
`<USERNAME>` is your account on the client and on the server, `<IP_HERDR>` is the
server address. Never commit a private key, a `known_hosts` file, or a filled-in
address: this repository's `.gitignore` already ignores `id_*` and `known_hosts`.

For the one-page version of all of this, plus Android/iOS clients, backups,
and the Tailscale publishing commands, see the
[master cheat sheet](master-cheat-sheet.md).

## Rules, in order

1. **One key per host, named for it.** `id_ed25519_herdr` on the client, never a
   shared default `id_ed25519` that other hosts also offer.
2. **Passphrase on the key, agent in front of it.** Type the passphrase once at
   `ssh-add`; every later `ssh` in the session is silent.
3. **`IdentitiesOnly yes` always.** The client offers exactly the configured key
   and nothing else, so stray keys cannot burn the server's `MaxAuthTries` budget
   or trigger extra passphrase prompts.
4. **The remote install string is one physical line.** Display wrapping in the
   terminal is fine; a copied newline inside the quotes is not.
5. **A tunnel is up only when a listener answers.** `ssh -fN` exit code alone is
   not proof (see Troubleshooting). Check the local port after starting.

## Which key manager per OS

Only free, open-source options are considered. The verdict first:

| OS | Primary (recommended) | Optional | License | Unlock once | Headless/CLI |
|---|---|---|---|---|---|
| Windows | OpenSSH Authentication Agent service | KeePassXC feeding the agent, or Pageant | BSD/ISC style (OpenSSH) [1][4] | Yes, `ssh-add` per boot | Yes, pure CLI |
| macOS | `ssh-agent` + Keychain (`--apple-use-keychain`) | KeePassXC feeding the agent | BSD (bundled OpenSSH) [1][4] | Yes, Keychain remembers | Yes, pure CLI |
| Linux desktop | `ssh-agent` (stock, or via GNOME Keyring) | KeePassXC feeding the agent, or `gpg-agent` | BSD (OpenSSH); GPL-2+/LGPL (GNOME Keyring) [1][4][6] | Yes | Yes |
| Linux headless/server | `ssh-agent` via `eval`, or `gpg-agent` SSH support | none needed | GPL-3.0 (GnuPG) [3] | Yes, per shell/agent lifetime | Yes, this is the point |

Three findings decide the table:

- **KeePassXC is a client, not an agent.** Its SSH Agent integration "does not
  provide an agent itself but works as a client for any agent implementation that
  is OpenSSH compatible": it pushes keys into the Windows OpenSSH agent or
  Pageant on Windows, and into the system `ssh-agent` on macOS/Linux, and removes
  them when its database locks [2]. It is a good vault for many keys, but it never
  replaces the per-OS agent, and it needs its GUI unlocked. GPL-3.0 [2].
- **`gpg-agent` cannot pair with KeePassXC.** The KeePassXC guide states GnuPG's
  SSH agent implementation "is not compatible with KeePassXC as it does not
  support removing keys" [2]. Pick `gpg-agent` or KeePassXC, not both.
- **KWallet is not an SSH agent.** KDE Wallet stores credentials; it does not
  provide an agent service or socket out of the box, so on KDE you still run
  `ssh-agent` or `gpg-agent` SSH support [7]. GNOME Keyring, by contrast, does
  provide one on modern distributions (the old custom agent was replaced by the
  stock OpenSSH agent; pre-3.27.92 had a buggy custom implementation) [2][6].

### What is installed on this host (checked 2026-12-11)

The headless server this playbook runs on is Debian 13 (trixie). Checked with
`command -v`, `apt-cache policy`, and `dpkg -c` on the downloaded `.deb`:

| Tool | State here | Detail |
|---|---|---|
| `ssh`, `ssh-keygen`, `ssh-add`, `ssh-agent` | installed | OpenSSH_10.0p2 Debian (client and server) |
| `gpg-agent` / `gpgconf` | installed | GnuPG 2.4.7; SSH socket `/run/user/0/gnupg/S.gpg-agent.ssh` answered `ssh-add -l` ("The agent has no identities", exit 1) |
| `keepassxc`, `keepassxc-cli` | **not installed** | Candidate `keepassxc-minimal 2.7.10+dfsg1-1` ships `/usr/bin/keepassxc-cli` (verified from the `.deb` contents), but the minimal package excludes the SSH agent plugin; that is `keepassxc-full`. Not installed here: this host is headless and neither is needed for the server side |
| `gnome-keyring` | not installed | Candidate 48.0-1 |
| `kwalletmanager` | not installed | Candidate 4:25.04.2-1 |
| `nc`, `curl` | installed | Used for tunnel verification below |

Exact install commands for a desktop machine (not run on this host):

```bash
# Debian/Ubuntu, desktop only. Minimal ships keepassxc-cli but NO SSH agent
# plugin; full includes the SSH agent integration. GUI application.
sudo apt install keepassxc-minimal   # CLI only for database operations
sudo apt install keepassxc-full      # + SSH agent integration, needs a desktop session
sudo apt install gnome-keyring       # GNOME desktops: provides the session ssh-agent
sudo apt install gnupg2              # gpg-agent with enable-ssh-support (Step 3)
```

```powershell
# Windows: no install needed while the built-in OpenSSH Client is present
# (verify with: ssh -V). Optional vault, GUI installer from keepassxc.org:
winget install KeePassXC.KeePassXC
```

```bash
# macOS: no install needed, OpenSSH is bundled. Optional vault:
brew install --cask keepassxc
```

## Step 1: retire the old key pair

Do not delete the old private key until a login with the new key is verified.
Rename it out of the default name so nothing offers it by accident, then remove
its line from the server later (Step 4 note).

```powershell
# Windows PowerShell. Replace <USERNAME> and the date.
$sshDir = "$env:USERPROFILE\.ssh"
Rename-Item "$sshDir\id_ed25519" "id_ed25519.retired-2026-12-11" -ErrorAction SilentlyContinue
Rename-Item "$sshDir\id_ed25519.pub" "id_ed25519.retired-2026-12-11.pub" -ErrorAction SilentlyContinue
ssh-add -l   # expect a list or "The agent has no identities."; a retired key may still be loaded, ignore it now
```

```bash
# Linux / macOS
mkdir -p ~/.ssh && chmod 700 ~/.ssh
for n in id_ed25519 id_ed25519.pub; do
  [ -f ~/.ssh/$n ] && mv ~/.ssh/$n ~/.ssh/$n.retired-2026-12-11
done
ssh-add -l   # a still-loaded retired key is harmless; the agent dies with the session
```

Alternative to a new pair: reset the passphrase in place with
`ssh-keygen -p -f ~/.ssh/id_ed25519` (Windows: add `.exe` if PowerShell does not
resolve it). Prefer the clean slate below when the old passphrase is forgotten
or the key was ever copied around.

## Step 2: generate the new Ed25519 key

```powershell
# Windows PowerShell
ssh-keygen -t ed25519 -C "<USERNAME>@herdr" -f "$env:USERPROFILE\.ssh\id_ed25519_herdr"
ssh-keygen -lf "$env:USERPROFILE\.ssh\id_ed25519_herdr.pub"
```

```bash
# Linux / macOS
ssh-keygen -t ed25519 -C "<USERNAME>@herdr" -f ~/.ssh/id_ed25519_herdr
ssh-keygen -lf ~/.ssh/id_ed25519_herdr.pub
```

Passphrase policy:

1. **Recommended: set a passphrase, unlock once into the agent (Step 3).** The
   file alone is useless without it, and you type it once per boot/session.
2. **Empty passphrase is a documented tradeoff, not a default.** Anyone who can
   read the private file owns the key: no second factor, no prompt. Acceptable
   only when all of these hold: single-user machine, full-disk encryption on,
   the key is scoped to this one host (`IdentitiesOnly yes` plus a dedicated
   file), and the server account is reachable only from trusted networks.
3. Never reuse the Windows/macOS login password as the key passphrase.

## Step 3: load the key into the agent, once

### Windows: OpenSSH Authentication Agent service

Run PowerShell **as Administrator** once [1][2]:

```powershell
Get-Service ssh-agent | Set-Service -StartupType Automatic
Start-Service ssh-agent
ssh-add "$env:USERPROFILE\.ssh\id_ed25519_herdr"   # type the passphrase once
ssh-add -l                                          # must list the new key's fingerprint
```

`ssh-agent` here is the client-side Authentication Agent service. It is a
different service from `sshd` (the SSH server); starting one does not start the
other. KeePassXC users select "OpenSSH for Windows" under Tools > Settings >
SSH Agent after enabling the service this way [2].

### macOS: Keychain

```bash
ssh-add --apple-use-keychain ~/.ssh/id_ed25519_herdr   # passphrase stored in Keychain
ssh-add -l
```

Add both lines to `~/.ssh/config` (Step 5) so later sessions load from the
Keychain without a prompt [5]:

```sshconfig
UseKeychain yes
AddKeysToAgent yes
```

### Linux desktop: `ssh-agent`

Most desktop sessions already export `SSH_AUTH_SOCK`. Check, then load [2]:

```bash
ssh-add -l   # fingerprint list or "The agent has no identities." = agent is running
ssh-add ~/.ssh/id_ed25519_herdr
```

In a bare terminal with no agent, start one for the session:

```bash
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/id_ed25519_herdr
```

### Linux headless (or any shell): `gpg-agent` SSH support

GnuPG 2.4.7 on this host already exposes the socket (see inventory). To use it:

```bash
mkdir -p ~/.gnupg && chmod 700 ~/.gnupg
printf 'enable-ssh-support\n' >> ~/.gnupg/gpg-agent.conf
gpgconf --kill agent
export SSH_AUTH_SOCK="$(gpgconf --list-dirs agent-ssh-socket)"
ssh-add ~/.ssh/id_ed25519_herdr   # pinentry asks once; cached per default-cache-ttl-ssh (1800 s)
ssh-add -l
```

On Windows, native GnuPG needs the separate `enable-win32-openssh-support`
option to serve the Windows OpenSSH client; prefer the Windows service above
there [3].

## Step 4: install the public key on the server

One physical line per remote command. The pattern is identical: stream the
`.pub` file over stdin, and let the remote shell create `~/.ssh` (700), append
the key, and fix `authorized_keys` to 600. `-i` plus `-o IdentitiesOnly=yes`
select exactly this key: without them, a pre-existing default
`~/.ssh/id_ed25519` is offered as well and prompts for its passphrase at every
step (observed on Windows, 2026-12-11), even though Step 1 should have retired
it. The flags make the install correct either way. The first connection still
falls back to the account password once, because the new key is not installed
yet; that single password prompt is expected, the triple passphrase prompt
is not.

```powershell
# Windows PowerShell: each command on ONE physical line. Do not wrap it.
$target = '<USERNAME>@<IP_HERDR>'   # edit once, then paste the next lines as-is
$keyPath = "$env:USERPROFILE\.ssh\id_ed25519_herdr"
ssh -i $keyPath -o IdentitiesOnly=yes $target 'mkdir -p ~/.ssh && chmod 700 ~/.ssh'
Get-Content "$keyPath.pub" | ssh -i $keyPath -o IdentitiesOnly=yes $target 'cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys'
```

```bash
# Linux / macOS: each command on ONE physical line. Do not wrap it.
ssh -i ~/.ssh/id_ed25519_herdr -o IdentitiesOnly=yes '<USERNAME>@<IP_HERDR>' 'mkdir -p ~/.ssh && chmod 700 ~/.ssh'
cat ~/.ssh/id_ed25519_herdr.pub | ssh -i ~/.ssh/id_ed25519_herdr -o IdentitiesOnly=yes '<USERNAME>@<IP_HERDR>' 'cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys'
```

Linux/macOS alternative, same result:

```bash
ssh-copy-id -i ~/.ssh/id_ed25519_herdr.pub '<USERNAME>@<IP_HERDR>'
```

Why the quoting is shaped this way:

- **Single quotes** tell the local shell "pass this literally". PowerShell does
  not expand inside single quotes, so `~` reaches the server untouched and is
  expanded **remotely** against the server account's home. Double quotes would
  expand variables on the client and can mangle `&&`.
- **`&&` chains** run each step only if the previous succeeded. A split line
  breaks this: `mkdir` loses its operand (`mkdir: missing operand`) and the
  bare path `/root/.ssh` becomes a command (`Is a directory`). That is failure
  2 above, and it is exactly what a wrapped copy-paste produces.
- **`cat >>` (append)** keeps keys already installed for other machines. Never
  use `>` here unless you intend to replace every key on the account.

Verify on the server immediately (read-only):

```bash
ssh -i ~/.ssh/id_ed25519_herdr -o IdentitiesOnly=yes '<USERNAME>@<IP_HERDR>' 'stat -c "%a %U %n" ~/.ssh ~/.ssh/authorized_keys; wc -l < ~/.ssh/authorized_keys; ssh-keygen -lf ~/.ssh/authorized_keys'
```

Expect `700`, then `600`, then the new key's fingerprint as the last line.
Revoke the retired key from Step 1 only after a login with the new key works:
remove its line (`grep -v "retired-comment-or-fingerprint"` is manual; edit the
file, keep the new line), then delete the local `.retired-*` private file.

## Step 5: client config with all eleven forwards

`~/.ssh/config` on Linux/macOS, `%USERPROFILE%\.ssh\config` on Windows (forward
slashes in paths work on Windows too):

```sshconfig
Host herdr
  HostName <IP_HERDR>
  User <USERNAME>
  Port 22
  IdentityFile ~/.ssh/id_ed25519_herdr
  IdentitiesOnly yes
  ExitOnForwardFailure yes
  ServerAliveInterval 30
  ServerAliveCountMax 3
  StrictHostKeyChecking accept-new
  LocalForward 127.0.0.1:3002 127.0.0.1:3002
  LocalForward 127.0.0.1:3010 127.0.0.1:3010
  LocalForward 127.0.0.1:7080 127.0.0.1:7080
  LocalForward 127.0.0.1:8000 127.0.0.1:8000
  LocalForward 127.0.0.1:8001 127.0.0.1:8001
  LocalForward 127.0.0.1:8765 127.0.0.1:8765
  LocalForward 127.0.0.1:8787 127.0.0.1:8787
  LocalForward 127.0.0.1:9010 127.0.0.1:9010
  LocalForward 127.0.0.1:11235 127.0.0.1:11235
  LocalForward 127.0.0.1:54545 127.0.0.1:54545
  LocalForward 127.0.0.1:51121 127.0.0.1:51121
```

Notes:

- The explicit `127.0.0.1:` bind keeps every forwarded port on the client
  loopback only, per the playbook rule in [README](README.md) and
  [security](security.md). Without it OpenSSH also binds IPv6 loopback.
- On Windows set `IdentityFile C:/Users/<USERNAME>/.ssh/id_ed25519_herdr`.
- Check what the client actually resolved, before blaming the server:

```bash
ssh -G herdr | grep -E '^(hostname|user|identityfile|identitiesonly|exitonforwardfailure|localforward) '
```

`localforward` must print 11 lines. On macOS also keep `UseKeychain yes` and
`AddKeysToAgent yes` from Step 3 inside the `Host herdr` block.

## Step 6: start, verify, stop the tunnel

```bash
# Any OS, from the client:
ssh -fN herdr
```

`-f` backgrounds after authentication, `-N` runs no remote command [4]. Then
verify listeners locally; exit code 0 is not proof (see Troubleshooting).

On Windows, `ssh -fN` can appear to hang: the backgrounded process keeps the
console handles, so the PowerShell prompt does not return even though the
tunnel is already listening (observed on OpenSSH_for_Windows 9.5p2,
2026-12-11). Check the listener first. To start the tunnel fully detached,
so the prompt returns immediately, use
`Start-Process ssh -ArgumentList '-fN','herdr' -WindowStyle Hidden`.

```powershell
# Windows PowerShell: every forwarded port must print True once
@(3002,3010,7080,8000,8001,8765,8787,9010,11235,54545,51121) | ForEach-Object { "$_ : $(Test-NetConnection 127.0.0.1 -Port $_ -InformationLevel Quiet -WarningAction SilentlyContinue)" }
```

```bash
# Linux / macOS: every port must print "open"
for p in 3002 3010 7080 8000 8001 8765 8787 9010 11235 54545 51121; do nc -z 127.0.0.1 $p && echo "$p open" || echo "$p closed"; done
ss -tln 'sport = :3002'   # Linux alternative: one LISTEN line per forwarded port
```

Stop the tunnel by killing only the `ssh` process that owns a forwarded port.
Never `pkill` by a broad name pattern from a host that also runs containers
(see [troubleshooting](troubleshooting.md): a name match can hit a neighbour):

```powershell
# Windows: find the owner of one forwarded port, then stop exactly that PID
$owner = (Get-NetTCPConnection -LocalPort 3002 -State Listen).OwningProcess
Stop-Process -Id $owner
```

```bash
# Linux / macOS: list candidates first, kill the one PID you identified
pgrep -af 'ssh -fN herdr'
pid=12345   # paste the PID of the tunnel you started, nothing else
kill "$pid"
```

## Step 7: Windows as a server (inbound), and RemoteForward

Steps 1-6 make Windows a client of `herdr`: outbound dial, plus eleven
`LocalForward` ports. Two things stay unproven until Windows also runs its
own SSH server: running commands *on* Windows from herdr (inbound), and
`RemoteForward`. First live check 2026-12-11 from herdr: `tailscale ping` to
the office PC answered via DERP relay at ~68 ms (direct path not
established), but TCP 22 refused connections. Reachable host, stopped
server: the signature of a missing `sshd` service. After an MSI install of
Win32-OpenSSH 10.4 (below), inbound key login, outbound `ssh herdr`, and both
`-L` and `-R` proofs passed the same day; `tailscale ssh` stayed blocked
(see Verification status).

On the Windows PC, PowerShell **as Administrator**, once:

```powershell
Get-WindowsCapability -Online -Name 'OpenSSH.Server*'
# If State is NotPresent, install first (one line):
# Add-WindowsCapability -Online -Name OpenSSH.Server~~~~0.0.1.0
Set-Service sshd -StartupType Automatic
Start-Service sshd
Get-Service sshd    # must print Running
```

Observed failure on the office PC, 2026-12-11: `Add-WindowsCapability` first
refused without elevation, then failed even elevated with `Interfaccia non
registrata` (interface not registered, a DISM servicing error). Fallback that
worked: the official Win32-OpenSSH MSI (asset name includes the version,
`OpenSSH-Win64-v10.4.0.0.msi`). One physical line per command; a pasted long
URL can split at the terminal width and silently drop `-OutFile`, so build
the URL from short pieces if the paste wraps:

```powershell
$dl = "https://github.com/PowerShell/"
$dl += "Win32-OpenSSH/releases/download/"
$dl += "10.4.0.0p1-Preview/"
$dl += "OpenSSH-Win64-v10.4.0.0.msi"
Invoke-WebRequest $dl -OutFile "$env:TEMP\OpenSSH-Win64.msi"
Start-Process "$env:TEMP\OpenSSH-Win64.msi" -Wait   # wizard: defaults through
Set-Service sshd -StartupType Automatic
Start-Service sshd
```

The installer adds a firewall rule for inbound TCP 22. With a third-party
firewall, allow the `sshd` program there instead of opening ports by hand.

Inbound key auth follows the Step 4 pattern, with one Windows trap: for an
account in the Administrators group, OpenSSH ignores
`%USERPROFILE%\.ssh\authorized_keys` and reads
`C:\ProgramData\ssh\administrators_authorized_keys` instead, accepting it
only when ACLs are restricted to Administrators and SYSTEM. Never send a
private key in chat to enable inbound login: generate a dedicated key pair
on the *calling* host and install only its public half here. On the office
PC, the herdr-side key pair `id_ed25519_to_windows` (fingerprint
`SHA256:5ZqCnHPB+hl6rM7UDfVFaXEhkTQ+6LDboRcF0jtUNw0`) was installed exactly
this way, 2026-12-11:

```powershell
New-Item -ItemType Directory -Force "$env:ProgramData\ssh"
Copy-Item "$env:USERPROFILE\.ssh\<PUBLIC_KEY_FILE>" "$env:ProgramData\ssh\administrators_authorized_keys" -Force
icacls "$env:ProgramData\ssh\administrators_authorized_keys" /inheritance:r /grant:r "Administrators:F" "SYSTEM:F"
Restart-Service sshd
```

`tailscale ssh <USERNAME>@<WINDOWS_HOST>` needs no key: Tailscale authenticates
the user, then dials the local sshd. Do not rely on it for a freshly
installed sshd, though: on 2026-12-11 it failed with `No ED25519 host key is
known ... strict checking` even after restarting both the Tailscale and
`sshd` services. Root cause confirmed later the same day: `tailscale set
--ssh` on the PC answers `The Tailscale SSH server is not supported on
windows` [9] — there is no server mode to enable on Windows, so the node
advertises no SSH host key. Direct key login (below) worked immediately and
is the supported path to a Windows peer.

From herdr, inbound direction:

```bash
ssh -o BatchMode=yes '<USERNAME>@<WINDOWS_IP>' 'hostname'   # key auth
tailscale ssh '<USERNAME>@<WINDOWS_HOST>' hostname          # Tailscale auth, no key
```

From Windows, outbound direction (proves the Step 5 config and loaded agent):

```powershell
ssh -o BatchMode=yes herdr hostname    # must print the server hostname, no prompt
Test-NetConnection 127.0.0.1 -Port 3002 -InformationLevel Quiet   # via the Step 6 tunnel
```

### LocalForward vs RemoteForward

| | `LocalForward` (`-L`) | `RemoteForward` (`-R`) |
|---|---|---|
| Listener | on the client, loopback | on the server, loopback, requested by the client |
| Path | connect to client `127.0.0.1:PORT`; SSH carries it to the target as the **server** sees it | connect to server `127.0.0.1:PORT`; SSH carries it back to the target as the **client** sees it |
| Use here | Step 5: the eleven herdr ports from the Windows browser | reach a service that exists only on/behind the Windows PC from herdr, with no inbound firewall rule: Windows dialed out, so the way back already exists |
| Config line | `LocalForward 127.0.0.1:3002 127.0.0.1:3002` | `RemoteForward 127.0.0.1:2223 127.0.0.1:22` (example) |

Proof pair (run from herdr; the second `ssh` rides inside the forward, so a
printed Windows hostname proves the forward carried it):

```bash
# -L: forward through to the Windows loopback SSH, then log in through it
ssh -fN -L 127.0.0.1:2222:127.0.0.1:22 '<USERNAME>@<WINDOWS_IP>'
ssh -p 2222 -o BatchMode=yes '<USERNAME>@127.0.0.1' hostname    # prints the Windows hostname

# -R: ask herdr to listen on 2223 and relay back to the Windows loopback SSH
ssh -fN -R 127.0.0.1:2223:127.0.0.1:22 '<USERNAME>@<WINDOWS_IP>'
ssh -p 2223 -o BatchMode=yes '<USERNAME>@127.0.0.1' hostname    # prints the Windows hostname
```

Canonical direction (`-R` opened by the Windows client, listener on herdr).
Same proof, roles reversed; this is the form a permanent Step 5
`RemoteForward` line would take:

```powershell
# Windows PowerShell, interactive local console:
Start-Process ssh -ArgumentList '-fN','-R','127.0.0.1:2223:127.0.0.1:22','herdr' -WindowStyle Hidden
```

```bash
# From herdr: must print the Windows computer name, proving the -R carried it
ssh -p 2223 -o BatchMode=yes '<USERNAME>@127.0.0.1' 'echo %COMPUTERNAME%'
```

Note: a tunnel started from inside a remote `ssh` session dies with that
session on Windows OpenSSH. The 2026-12-11 canonical proof therefore ran the
same `ssh.exe -fN -R ... herdr` command from a one-shot scheduled task,
verified the listener on herdr, connected through it, then stopped the exact
PID and unregistered the task. Interactive local launch needs no task.

Stop each test tunnel by its exact PID (Step 6 rules). A permanent
`RemoteForward` line in the client's Step 5 block publishes that port on
herdr for every `ssh -fN herdr`; loopback binds need no server change
(the default `AllowTcpForwarding yes` allows them), while binds beyond
loopback need `GatewayPorts` server-side.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `Enter passphrase` three times, then `Permission denied (publickey,password)` | Key has a passphrase, agent not loaded (or not running); each offered identity prompts once | Step 3 per OS, then `ssh-add -l` must list the key. `IdentitiesOnly yes` (Step 5) stops other keys from prompting |
| `mkdir: missing operand` / `bash: line 2: /root/.ssh: Is a directory` | The remote string was wrapped or split by newline inside the quotes: `mkdir` lost its operand and the path ran as a command | Step 4 verbatim, one physical line. If you must use line continuation, break **outside** the quoted remote string (PowerShell backtick between local arguments), never inside it |
| PowerShell here-string never ends / parser error | Closing delimiter was indented. PowerShell requires the closing `'@` to start in column 1, and the opening `@'` to end its line with nothing after it | See the example below this table; keep the closing delimiter flush left |
| Still asks for a password | Wrong effective config, key not installed, unloaded agent, or wrong server user | `ssh -G herdr` (Step 5 check), `ssh-add -l`, `ssh -v herdr` (look for `Offering public key:` then `Authentication succeeded`), server-side `stat` 700/600 and `wc -l` from Step 4. Also confirm `User` matches the account whose `authorized_keys` holds the key |
| `bind [127.0.0.1]:3002: Address already in use` with `-fN` | An old tunnel (or another program) owns the local port. In a throwaway-sshd test the background child printed this error while the `-fN` parent still exited 0, so the exit code did not report it | Stop the old tunnel (Step 6 owner lookup), then verify with `Test-NetConnection`/`nc`/`ss`. The listener check is authoritative, not `$?` |
| `Connection refused` on the Windows PC's port 22 from herdr, also via `tailscale ssh` | Host answers (ping/Tailscale OK) but nothing listens on 22: `sshd` stopped or the OpenSSH Server capability not installed | Step 7: install if `NotPresent`, `Set-Service sshd -StartupType Automatic`, `Start-Service sshd`, confirm `Running`. If DISM answers `Interfaccia non registrata`, use the Win32-OpenSSH MSI fallback in Step 7 |
| `tailscale ssh` fails with `No ED25519 host key is known ... strict checking` against the Windows PC | Expected: Tailscale SSH servers are not supported on Windows [9]; verified on the PC itself (`tailscale set --ssh` -> `The Tailscale SSH server is not supported on windows`), peer `RunSSH` empty | Do not attempt to enable it on Windows. Use direct key login to the Tailscale IP (Step 7); `tailscale ssh` remains for Linux/macOS peers only |
| A `-fN` tunnel started over a remote `ssh` command vanishes when the session ends | Windows OpenSSH child processes started with `Start-Process` from a remote session are torn down with the session | Start tunnels from an interactive local console, or via a scheduled task when they must be launched remotely (Step 7 canonical proof) |
| Windows answers `Permission denied (publickey)` although the key is in `%USERPROFILE%\.ssh\authorized_keys` | The account is an administrator: sshd reads `C:\ProgramData\ssh\administrators_authorized_keys` instead, and rejects it if ACLs are wider than Administrators/SYSTEM | Step 7: put the key in `administrators_authorized_keys` and restrict its ACLs to Administrators + SYSTEM only |
| Every key refused although present in `administrators_authorized_keys`; pasted commands arrive split/reversed in PowerShell and prompt lines execute as commands (`PS` is a `Get-Process` alias) | Inherited ACEs make sshd reject the whole file, a public key split across two lines is invalid, chat paste mangles multi-line commands, and a non-elevated Administrators session gets `Access denied` (UAC token) | Elevated PowerShell; type short commands manually, one line at a time, verifying output each step. `Get-Content` the file (one line per key; repair split lines preserving existing keys), then `icacls <file> /inheritance:r`, `/grant "SYSTEM:F"`, `/grant "Administrators:F"`. No `sshd` restart needed for file/ACL-only changes |
| A `-R` forward never answers on the server | Server refused the bind (`AllowTcpForwarding no`), wrong bind address, or the target is not listening where the *client* sees it | Client `-v` output must show `remote forward success`; confirm the target listens on the client's loopback (`Test-NetConnection` on the client); keep binds on loopback unless `GatewayPorts` is set server-side |
| `ssh -fN herdr` appears hung on Windows, prompt never returns | Backgrounded ssh keeps the console handles on Windows OpenSSH; the tunnel is usually already listening (observed 2026-12-11) | Check the listener with `Test-NetConnection` (Step 6). Start detached with `Start-Process ssh -ArgumentList '-fN','herdr' -WindowStyle Hidden` |
| `Permission denied (publickey)` immediately, no prompt | Server rejected the key: wrong user, key line missing, or modes too open (`Authentication refused: bad ownership or modes`, observed in the local test when a path component was world-writable) | Step 4 verify block server-side; `~/.ssh` 700, `authorized_keys` 600, both owned by the login user |
| `REMOTE HOST IDENTIFICATION HAS CHANGED` | Server reinstalled or address reused; or a stale `known_hosts` entry | Verify the new fingerprint out of band first, then remove only that host's line (`ssh-keygen -R <IP_HERDR>`) and reconnect. Never bypass with `StrictHostKeyChecking no` as a permanent setting |

PowerShell here-string, correct shape (closing delimiter in column 1):

```powershell
$remote = @'
mkdir -p ~/.ssh && chmod 700 ~/.ssh
'@
$remote
```

If a line does not parse, the usual cause is one leading space before the
closing `'@`, or trailing text after the opening `@'` on the same line.

Debug ladder when a login still fails, in order: `ssh -G herdr` (what the client
resolved), `ssh-add -l` (what the agent holds), `ssh -v herdr` (what was offered
and answered), then the server-side `stat`/`wc -l` block from Step 4. Stop at
the first line that disagrees with this document.

## Verification status

Evidence labels per [docs index](../README.md#evidence-labels), most recent run:
local checks 2026-12-11 against a throwaway `sshd` on `127.0.0.1:2223` with
temporary keys. The Windows row was run by the operator on the office PC
against the live host (session transcript, 2026-12-11). Office-PC inbound-key
rows were re-verified 2026-12-12 against `DESKTOP-VI6RC2T` (`100.95.231.124`):
see the re-verification row below.

| Item | Status | Evidence |
|---|---|---|
| Single-line remote install shape, append on top of an existing key, resulting modes 700/600 | PASS | Throwaway sshd login, install exit 0, `stat` printed `700`/`600`, 2 lines in `authorized_keys` |
| Passphrase key without agent under `BatchMode=yes` fails fast (exit 255, no prompt hang) | PASS | Same test, login refused immediately |
| Agent unlock-once, then silent `BatchMode` login | PASS | `ssh-add` fed once via askpass, subsequent `ssh` printed the marker, exit 0 |
| `gpg-agent` SSH socket answers on this headless host | PASS | `gpgconf --list-dirs agent-ssh-socket` path answered `ssh-add -l` with no identities |
| Eleven-`LocalForward` config with `IdentitiesOnly yes` and `ExitOnForwardFailure yes` parses | PASS | `ssh -G herdr` printed both flags and exactly 11 `localforward` lines |
| Background tunnel start/stop with listener verification (`ss`, `nc`) | PASS | Free local ports bound on start, gone after `kill` of the identified PID |
| `ExitOnForwardFailure` busy-port behaviour under `-fN` | NOT VERIFIED as an exit-code signal | Background child printed `Address already in use`; parent exited 0 in the test. Documented as: verify the listener |
| Windows end-to-end on the office PC (agent service, key generation, `ssh-add`, config fix, silent login, detached tunnel) | PASS (operator-run) | Session transcript 2026-12-11: silent `CONNECTION_OK` login with no password prompt, ports 3002 and 9010 `True` via `Test-NetConnection` after a detached restart. Full eleven-port loop after the final restart NOT RUN |
| Tailscale reachability herdr -> office Windows PC | PASS, relay only | `tailscale ping` 2026-12-11: pongs via DERP relay ~68 ms, direct connection not established (exit 1); traffic is relayed, not direct |
| TCP 22 / `sshd` inbound on the office Windows PC | PASS after MSI install | First observed `Connection refused` (service missing), then `Add-WindowsCapability` failed elevated with `Interfaccia non registrata`; Win32-OpenSSH 10.4 MSI installed, banner `OpenSSH_for_Windows_10.4`, port 22 open from herdr |
| Inbound key login herdr -> Windows (`id_ed25519_to_windows`, `administrators_authorized_keys` + restricted ACLs) | PASS | Direct `ssh Admin@<WINDOWS_IP>` printed the Windows computer name, exit 0. Private key stayed on herdr; only the public half was copied on the PC |
| Inbound key login re-verification herdr -> office PC `DESKTOP-VI6RC2T` | PASS | 2026-12-12: `ssh Admin@100.95.231.124` exit 0 with both `herdr-home` (`SHA256:02ediBG3o2i8gImcH6kRC8hPpSRwHiuBg6N0kohnw/k`) and `id_ed25519_to_windows` (`SHA256:5ZqCnHPB+hl6rM7UDfVFaXEhkTQ+6LDboRcF0jtUNw0`); `whoami` = `desktop-vi6rc2t\admin`, Windows `10.0.26200.10075`. Required: repair a split key line (other keys preserved) + restrict ACL to SYSTEM/Administrators only. Note: the SSH session PATH on this host equals the Machine PATH only (User PATH is not merged) |
| Outbound Windows -> herdr (`ssh herdr hostname` from Windows) | PASS | Printed `herdr`, exit 0; the PC's existing `ssh herdr` tunnelprocess also held listeners on all eleven forwarded ports on the Windows loopback |
| `tailscale ssh` herdr -> office Windows PC | NOT APPLICABLE (unsupported) | `tailscale set --ssh` on the PC, 2026-12-11: `The Tailscale SSH server is not supported on windows`; peer `RunSSH` empty in `tailscale status --json`. Client symptom: `No ED25519 host key is known ... strict checking` (exit 255). Direct key login works (row above) |
| Eleven forwarded services listening on herdr | PASS | `ss -tln` per port 2026-12-11: all eleven ports LISTEN on 127.0.0.1 |
| Live `-L` proof (`-L 2222` herdr -> Windows loopback SSH) | PASS | Listener on herdr 2222, login through it printed the Windows computer name, exit 0; test tunnel PID killed after |
| Live `-R` proof, herdr client -> Windows server listener | PASS | `netstat` on Windows showed `127.0.0.1:2223 LISTENING` while the herdr `-R` tunnel was up; tunnel killed after |
| Live `-R` proof, canonical (Windows client -> herdr listener 2223) | PASS | `ssh.exe -fN -R 127.0.0.1:2223:127.0.0.1:22 herdr` via one-shot scheduled task; herdr listener appeared, login through 2223 printed the Windows computer name, exit 0; tunnel PID stopped and task unregistered after |
| macOS Keychain flags, KeePassXC settings path | NOT RUN | No macOS machine available; quoted from cited vendor documentation |
| `keepassxc-cli` installed on this host | NOT RUN | Headless host; package contents verified from the downloaded `.deb` only (`dpkg -c`) |

## Sources

Retrieved 2026-12-11 unless noted as local checks.

1. Microsoft Learn, "Key-Based Authentication in OpenSSH for Windows" (ssh-agent service, `ssh-keygen`/`ssh-add`):
   <https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_keymanagement>
2. KeePassXC User Guide, "SSH Agent Integration" (client-not-agent model, Windows service commands, `gpg-agent` incompatibility, GPL-3.0):
   <https://keepassxc.org/docs/KeePassXC_UserGuide>
3. GnuPG manual, `gpg-agent` (`enable-ssh-support`, `enable-win32-openssh-support`, `gpgconf --list-dirs agent-ssh-socket`):
   <https://www.gnupg.org/documentation/manuals/gnupg/gpg-agent.html>
4. OpenSSH `ssh_config(5)` (`IdentitiesOnly`, `LocalForward`, `ExitOnForwardFailure`, `ServerAliveInterval`):
   <https://man.openbsd.org/ssh_config.5>
5. OpenSSH `ssh-add(1)` (`-l`, `--apple-use-keychain`, `UseKeychain`, `AddKeysToAgent`):
   <https://man.openbsd.org/ssh-add.1>
6. GNOME Keyring SSH agent notes (stock OpenSSH agent on modern distributions, `--components=ssh` history) and Debian copyright file (GPL-2+/LGPL-2.1+ mix):
   <https://wiki.gnome.org/Projects/GnomeKeyring/Ssh>,
   <https://metadata.ftp-master.debian.org/changelogs/main/g/gnome-keyring/gnome-keyring_48.0-1_copyright>
7. ArchWiki, "KWallet" (credential store, no SSH agent service out of the box):
   <https://wiki.archlinux.org/title/Kwallet>
8. Local inventory, 2026-12-11: `apt-cache policy` and `dpkg -c` on `keepassxc-minimal 2.7.10+dfsg1-1` (ships `/usr/bin/keepassxc-cli`; SSH agent plugin only in `keepassxc-full`), `ssh -V` (OpenSSH_10.0p2), `gpg --version` (2.4.7), `ss -tlnp` (all eleven forwarded ports listening on the server).
9. Tailscale, "Tailscale SSH" (server support by OS) and "SSH over Tailscale": <https://tailscale.com/docs/features/tailscale-ssh>, <https://tailscale.com/docs/reference/ssh-over-tailscale>; live check 2026-12-11: `tailscale set --ssh` on the office PC answered `The Tailscale SSH server is not supported on windows`.
10. Microsoft Learn, "Get started with OpenSSH Server for Windows": <https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_install_firstuse>
11. Live office-PC / herdr tests, 2026-12-11 (this session): Win32-OpenSSH release `10.4.0.0p1-Preview` asset list via `gh api repos/PowerShell/Win32-OpenSSH/releases/latest`; `nc`/`ssh`/`tailscale ping` probes; inbound key login and `-L`/`-R` proofs in Step 7. Upstream: <https://github.com/PowerShell/Win32-OpenSSH/releases/tag/10.4.0.0p1-Preview>

Related: [ssh-keygen flow in `cli-login.md`](cli-login.md),
[forwarding mechanics in `ssh-forwarding-media.md`](ssh-forwarding-media.md),
host-side key rules in [`docs/proxmox/access.md`](../proxmox/access.md) (note: its
server-side paths apply to the Proxmox host, this document to a Linux SSH login).
