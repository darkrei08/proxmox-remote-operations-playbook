# SSH forwarding and image transfer from Windows

This runbook covers SSH local forwarding, background ("fast") forwarding, the related cases described in the reference article, and image transfer to or from terminal-driven agents. It preserves the rules in [Remote Access Playbook](README.md): a service is unreachable until something listens on a reachable address, loopback is local to the machine that owns it, and Serve is tailnet-only.

Primary source: [Guida Completa al SSH Port Forwarding Sicuro: Tunneling e Best Practice](https://www.alessioligabue.it/blog/ssh-port-forwarding-tunneling), retrieved 2026-11-29 through BrowserOS neo after direct HTTP and Firecrawl both received HTTP 403. OpenSSH syntax is checked against [ssh(1)](https://man.openbsd.org/ssh.1), retrieved 2026-11-29 with the reusable data-search stack.

## Prerequisites

- Windows 10/11 with OpenSSH Client. Verify with `ssh -V`.
- A reachable SSH server with public-key authentication. Use `BatchMode=yes`, `IdentitiesOnly=yes` and an explicit identity for unattended runs.
- The destination service must listen on the target side. Local forwarding does not start a dead service.
- Use a dedicated local port. Check `Address already in use` before blaming the remote host.
- Keep forwarded listeners on `127.0.0.1` unless another machine must connect. `-g` allows remote hosts to connect to local forwarded ports and should be avoided by default.

## Local forwarding (`ssh -L`)

Local forwarding maps a TCP port on the client to a host and port reachable from the SSH server.

```bash
ssh -L [LOCAL_PORT]:[DESTINATION_HOST]:[DESTINATION_PORT] [USER]@[SSH_SERVER]
```

Example from the reference article: a MySQL service that listens only on the server's loopback.

```bash
ssh -L 3307:127.0.0.1:3306 admin@server-aziendale.com
```

Then connect the local database client to `127.0.0.1:3307`. The `127.0.0.1` in the middle of the command is interpreted on the SSH server, not on Windows.

A local port deliberately bound to loopback can be made explicit:

```bash
ssh -L 127.0.0.1:8080:127.0.0.1:80 user@host
```

OpenSSH states that an empty bind address or `*` exposes the local forwarded port on all interfaces; `localhost` restricts it to local use.

### Windows OpenSSH Client

PowerShell uses the same syntax:

```powershell
ssh -i "$env:USERPROFILE\.ssh\herdr-home" `
  -o BatchMode=yes `
  -o IdentitiesOnly=yes `
  -L 127.0.0.1:8080:127.0.0.1:80 `
  user@host
```

Verify the listener from the same Windows session:

```powershell
Test-NetConnection 127.0.0.1 -Port 8080
```

### PuTTY equivalent

The reference article gives this Windows GUI path:

1. Set **Host Name** to the SSH server.
2. Go to **Connection > SSH > Tunnels**.
3. Set **Source port** to the local port, for example `9090`.
4. Set **Destination** to `127.0.0.1:80`.
5. Click **Add**, then **Open**.

## Background or "fast" forwarding (`-f -N`)

The reference article recommends `-N` and `-f` to keep a tunnel active without occupying a shell:

```bash
ssh -f -N -L 8080:localhost:80 user@host
```

OpenSSH defines `-N` as "do not execute a remote command" and `-f` as "go to background just before command execution"; `-f` implies `-n`. Add forward-failure checking so the background process does not report success before the listener exists:

```bash
ssh -f -N -o ExitOnForwardFailure=yes \
  -L 127.0.0.1:8080:127.0.0.1:80 user@host
```

On Windows PowerShell, use a multi-line command instead of Unix line continuations:

```powershell
ssh -f -N -o ExitOnForwardFailure=yes `
  -L 127.0.0.1:8080:127.0.0.1:80 `
  user@host
```

To stop a foreground tunnel, press `Ctrl+C` in that terminal. A background tunnel is stopped by terminating its `ssh` process; record the local port and owner before doing so.

## Related forwarding cases from the reference article

### Remote forwarding (`-R`)

Remote forwarding exposes a service from the local machine on the SSH server. The article describes it as useful for demos. Keep the bind target restricted and avoid broad exposure:

```bash
ssh -N -R 127.0.0.1:9090:127.0.0.1:3000 user@host
```

### Dynamic forwarding (`-D`)

Dynamic forwarding turns the SSH server into a SOCKS proxy for applications that support one:

```bash
ssh -N -D 127.0.0.1:1080 user@host
```

The article recommends it for encrypting web traffic on untrusted Wi-Fi. It forwards application traffic that is configured to use the SOCKS proxy; it is not a system-wide VPN.

### Bastion or jump host (`-J`)

OpenSSH documents `-J` as a shortcut for `ProxyJump`. The reference article describes a bastion as the single hardened entry point for an internal network:

```bash
ssh -J bastion-user@bastion.example target-user@internal-host
```

### Persistent tunnels

The article names `autossh` for restarting a tunnel after a link failure. Do not treat a foreground `ssh` command or `-f` as a supervised service.

### SSH agent and key handling

The article recommends an SSH agent to avoid repeated passphrase entry and intermediate key exposure. OpenSSH's `ssh-agent` holds decrypted private keys in memory. Use `-i` with a dedicated key and `IdentitiesOnly=yes` when the host requires a specific identity.

### Server-side control

The article names `AllowTcpForwarding` as the server-side control for port forwarding. Change it only in the SSH server configuration with an explicit task; this document does not change server behavior.

## Troubleshooting

| Error | Article's cause | Action |
|---|---|---|
| `Address already in use` | Local port occupied | Pick another local port, for example `8081`. |
| `Connection Refused` in the browser | Tunnel active, but the SSH server cannot reach the destination | Verify the destination host, destination port and remote firewall. |
| `Permission denied` | Key not recognized or permissions wrong | Use an SSH agent or the correct `-i` identity. |

Always separate the three checks:

1. The SSH login works: `ssh user@host 'hostname'`.
2. The destination listens on the server: `ssh user@host 'ss -tlnp'`.
3. The local listener exists on Windows: `Test-NetConnection 127.0.0.1 -Port <LOCAL_PORT>`.

## Browser-control and CDP screenshots from a provider agent

CDP access, screenshot production and image-file transfer are three different operations:

1. **CDP endpoint access** exposes an HTTP discovery endpoint and a WebSocket debugger URL. It does not move files.
2. **Browser screenshot production** uses `Page.captureScreenshot`, returning PNG or JPEG bytes as Base64, or a BrowserOS MCP screenshot tool.
3. **Image transfer** uses `scp`, `sftp`, Taildrop, or an agent image block. `ssh -L` and `ssh -R` only forward TCP ports.

Official sources checked on 2026-11-29: [Chrome remote debugging](https://developer.chrome.com/docs/devtools/remote-debugging/local-server), [Chrome DevTools Protocol `Page`](https://chromedevtools.github.io/devtools-protocol/tot/Page/), [BrowserOS with Claude Code](https://docs.browseros.com/browseros/features/use-with-claude-code.md), [BrowserOS `llms.txt`](https://docs.browseros.com/llms.txt), and local Pi [MCP](https://raw.githubusercontent.com/earendil-works/pi/main/packages/coding-agent/docs/mcp.md) and [CLI](https://raw.githubusercontent.com/earendil-works/pi/main/packages/coding-agent/docs/cli.md) documentation. Herdr mechanisms come from [Herdr core commands](https://github.com/herdrdev/herdr-core/blob/master/docs/commands.md), [Herdr core schema](https://github.com/herdrdev/herdr-core/blob/master/schema/README.md), [Herdr TUI remote persistence](https://herdr.dev/tui/docs/persistence-remote/), [Herdr TUI Windows beta](https://herdr.dev/tui/docs/windows-beta/), [Herdr TUI config](https://herdr.dev/tui/docs/config-reference/), [Herdr TUI CLI](https://herdr.dev/tui/docs/cli-reference/), and [Herdr App commands](https://github.com/herdrdev/herdr-app/blob/master/docs/commands.md).

## Image transfer into Herdr targets

Herdr has no dedicated image-transfer TCP port. Use SSH/SCP or the target's file/path primitives; `ssh -L` only forwards the port that carries the transferring protocol.

### Herdr core

Verified mechanism: `hc put <terminal> <file>`. From a Windows terminal with a Herdr core machine named `workbox`:

```powershell
hc machine add --name workbox user@host:2222
hc machine login workbox
hc put workbox/t7 .\image.png
```

`hc put` preserves the filename and prints the landing path. `hc connect` exposes JSON-RPC on stdin/stdout through `$XDG_RUNTIME_DIR/herdr-core/<session>.sock`, or a Windows named pipe; `HC_SOCKET` overrides the endpoint. The `terminal.put` RPC sends file data. There is no documented `hc get` binary download; use `scp -P 2222 user@host:/tmp/image.png .\image.png` to receive a file on Windows.

### Herdr TUI

Verified mechanism for a remote TUI: clipboard image bridge over the existing SSH connection.

```powershell
herdr --remote ssh://user@host:2222
# In Herdr config: [keys] remote_image_paste = "ctrl+v"
# Copy the image to the local clipboard, then press Ctrl+V in the target pane.
```

Herdr stages a remote temporary file and pastes its path; the exact remote temporary path is not documented or stable. Local Windows clipboard-image support in the TUI is documented as unsupported. `herdr pane send-text` and `herdr pane read` are text operations, not binary file transfers. `kitty_graphics = true` renders Kitty graphics in a compatible outer terminal; it does not transfer a file.

### Herdr App

Verified mechanism: focus a terminal, then paste the image as a path:

```text
herdr-app do terminal.paste_image
```

The app stages the image on that terminal's machine and inserts the generated path; TIFF and BMP are converted to PNG. Screenshots are produced with `herdr-app shot [file.png]`; the default filename is `herdr-shot.png` and the command prints an absolute path. Arbitrary image download from the app is not documented.

### Windows SSH identities and key use

Windows has two distinct SSH key roles. Keep them separate:

- The inbound key authenticates a trusted Linux host to Windows `sshd`. Its private key stays on Linux; only the public line belongs in `C:\ProgramData\ssh\administrators_authorized_keys` for an administrator account.
- The outbound key authenticates Windows to a Linux SSH server. Its private key stays at `C:\Users\Ema-pc\.ssh\id_ed25519_windows_to_herdr`; the public line is installed on the Linux target.

The Windows-owned outbound key is ED25519 and its verified fingerprint is:

```text
256 SHA256:OLS2TWj4UcvbmYb1VwniEbFWevu/ChErw94WPjGtlrA windows-to-herdr (ED25519)
```

Generate a replacement only on Windows and only when the old key is revoked. Never commit, print, or use Taildrop for a private key.

```powershell
$keyPath = "$env:USERPROFILE\.ssh\id_ed25519_windows_to_herdr"
ssh-keygen.exe -q -t ed25519 -C "windows-to-herdr" -f $keyPath
ssh-keygen.exe -lf "$keyPath.pub"
Get-Content "$keyPath.pub"
```

Use the key explicitly when starting a tunnel from Windows:

```powershell
ssh -f -N -o BatchMode=yes -o IdentitiesOnly=yes `
  -i "$env:USERPROFILE\.ssh\id_ed25519_windows_to_herdr" `
  -L 127.0.0.1:8080:127.0.0.1:80 `
  <user>@<ssh-server>
```

Use `-i $keyPath` with `scp` and `sftp` as well. `ssh -L` carries the application protocol; it does not replace key authentication. See [Windows workstation SSH key](../proxmox/access.md#windows-workstation-ssh-key) for the verified inbound state and address-check procedure.

### Generic SSH and Taildrop

For any target that can read a local path:

```powershell
scp -P 2222 .\image.png user@host:/tmp/image.png
ssh -p 2222 user@host 'printf "%s\n" /tmp/image.png'
```

Taildrop works over Tailscale but has no documented Herdr API integration:

```powershell
tailscale file cp .\image.png <tailnet-host>:
```

Treat Taildrop as transport to a device inbox, not as an image injection into a Herdr pane.

### Image mechanism status

| Target | Send | Receive/screenshot | Boundary |
|---|---|---|---|
| Herdr core | PASS `hc put`; PASS `terminal.put` RPC | BLOCKED for built-in binary download; use `scp` | No dedicated image port. |
| Herdr TUI | PASS remote clipboard bridge | PASS display only via `kitty_graphics`; not a file transfer | Local Windows clipboard bridge unsupported; remote temp path undocumented. |
| Herdr App | PASS `terminal.paste_image` | PASS `herdr-app shot` | Arbitrary image download undocumented. |
| Generic Windows | PASS `scp`, `sftp`, Taildrop | PASS `scp`, BrowserOS/CDP screenshot | Taildrop has no Herdr API. |

### Browser on the SSH server, viewed or driven from Windows

On the SSH server, Chrome must use a separate profile:

```bash
google-chrome --remote-debugging-port=9222 --user-data-dir=/tmp/chrome-cdp
```

From Windows, forward the CDP port to local loopback:

```powershell
ssh -f -N -o ExitOnForwardFailure=yes `
  -L 127.0.0.1:9222:127.0.0.1:9222 user@ssh-server
Invoke-RestMethod http://127.0.0.1:9222/json/version
Invoke-RestMethod http://127.0.0.1:9222/json
```

The local Pi agent can then attach to the forwarded endpoint through an MCP/Agent Mail configuration, or the operator can open `http://127.0.0.1:9222` in a local Chrome instance. CDP method `Page.captureScreenshot` accepts `{"format":"png","captureBeyondViewport":true}` or `{"format":"jpeg","quality":85}` and returns Base64 in `data`.

### Browser on Windows, driven by a provider agent on the SSH server

Start Chrome on Windows with a dedicated debugging profile:

```powershell
chrome.exe --remote-debugging-port=9222 --user-data-dir="$env:TEMP\chrome-cdp"
Invoke-RestMethod http://127.0.0.1:9222/json/version
```

Expose that Windows listener to the remote agent with a remote forward:

```powershell
ssh -f -N -o ExitOnForwardFailure=yes `
  -R 127.0.0.1:9222:127.0.0.1:9222 user@ssh-server
```

The first `127.0.0.1` is the listener created on the SSH server; the second is Windows loopback seen from the SSH client. Keep the server-side bind on loopback unless another tailnet device genuinely needs access.

BrowserOS exposes browser control over MCP. The local project instruction records `http://127.0.0.1:9010/mcp`; BrowserOS documentation gives `http://127.0.0.1:9239/mcp` as a common endpoint. Read the endpoint from the browser's own **MCP** page instead of guessing. Pi accepts an HTTP MCP server with:

```bash
pi mcp add browseros --url http://127.0.0.1:<verified-port>/mcp
pi mcp list
```

This adds configuration only when executed; it is shown here as a documented procedure, not applied by this repository change.

### Sending and receiving image files

Forwarding a port does not copy an image. Use file transfer explicitly. From Windows to the SSH server:

```powershell
scp .\shot.png user@ssh-server:/tmp/shot.png
# non-default SSH port:
scp -P 2222 .\shot.png user@ssh-server:/tmp/shot.png
```

From the SSH server to Windows:

```powershell
scp user@ssh-server:/tmp/shot.png "$env:USERPROFILE\Downloads\shot.png"
sftp user@ssh-server
```

Pi can include an image in the first prompt with `@path`, and extensions can pass an image block `{type: "image", data, mimeType}` or call `pi.sendUserMessage([...])` with text and image parts. A BrowserOS screenshot saved to a file therefore becomes usable by Pi as `@C:\path\to\shot.png`, while raw CDP Base64 must be decoded to a file first.

### Browser/CDP verification status

| Item | Status | Boundary |
|---|---|---|
| CDP flags, discovery endpoints and `Page.captureScreenshot` | PASS from official docs, NOT RUN in this task | No live browser was started or contacted. |
| `-L`/`-R` TCP forwarding semantics | PASS from OpenSSH docs, NOT RUN end to end | Replace placeholders with verified hosts and ports. |
| BrowserOS MCP screenshot capability | PASS from BrowserOS docs, NOT RUN end to end | Endpoint must be read from the browser UI. |
| Pi `@path`, MCP and image blocks | PASS from local Pi docs, NOT RUN end to end | Pi/BrowserOS image-result shape remains unverified. |
| Official Codex browser/CDP extension documentation | NOT FOUND in the bounded search | Do not claim a verified Codex-specific command. |
