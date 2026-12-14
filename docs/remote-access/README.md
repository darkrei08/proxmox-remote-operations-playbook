# Remote Access Playbook

How to reach a headless Linux host over Tailscale: a VNC desktop, a real browser that
you and an AI agent can share, and the login flows that CLI tools need.

Everything here comes from a working Debian 13 host that runs Docker services, a
headless Firefox on Xvfb behind noVNC, and a containerized browser driven by an agent.
The failure modes documented here are the ones that actually happened, including two
that look like firewall problems and are not.

## The rules, in order

1. **A service is unreachable until something listens on a reachable address.** Run
   `ss -tlnp` before you touch a firewall.
2. **`-p 127.0.0.1:PORT:PORT` means loopback only.** Only a proxy that runs on the same
   loopback can help, and that is exactly what Tailscale Serve is.
3. **Never audit a process by name.** The host sees processes from every container, so
   `pgrep` reports services that are not listening in your network namespace.
4. **Path prefixes break web consoles.** Give every UI its own port.
5. **Serve is tailnet-only; Funnel is the internet.** They are different commands and
   different risks.

## Choose the method

| Need | Method | Doc |
|---|---|---|
| All platforms in one page: open, keys, copy, tunnels, backup, Tailscale publishing | start here | [Master cheat sheet](master-cheat-sheet.md) |
| Several web UIs on one host | `tailscale serve` per port | [Tailscale access](tailscale-access.md) |
| A name that survives replacing the host | Tailscale Services | [Tailscale access](tailscale-access.md#tailscale-services) |
| A browser you and an agent share | one containerized browser, noVNC on loopback, then Serve | [Browser access](browser-access.md) |
| A desktop on a host without Docker | Xvfb plus Firefox plus x11vnc, legacy | [Browser access](browser-access.md#pattern-b-a-headless-firefox-desktop-on-the-host) |
| CLI OAuth login with a loopback callback | browser inside the box, or `ssh -L` | [CLI login](cli-login.md) |
| Local, background, remote or dynamic SSH forwarding | scoped `ssh -L`, `-f -N`, `-R`, `-D` | [SSH forwarding and media transfer](ssh-forwarding-media.md) |
| New or broken SSH key on Windows, Linux, or macOS | clean-slate Ed25519 key, agent unlock-once, one-line key install, eleven-port `~/.ssh/config` tunnel | [SSH key access](ssh-key-access.md) |
| Windows VM SSH, WinRM, or RDP | guest service, firewall, Proxmox, and bridge checks | [Windows guest ports](windows-guest-ports.md) |
| Something does not answer | failure taxonomy | [Troubleshooting](troubleshooting.md) |
| Before exposing anything | exposure rules | [Security](security.md) |

**One browser, two drivers.** The default is a single containerized browser that you
watch over noVNC and the agent drives over CDP or MCP, with one profile volume holding
the logins. Two browsers in front of the same tailnet means two sets of credentials,
two things to patch, and two answers to "which one is logged in". The Xvfb plus
Firefox pattern stays documented because it needs a third of the memory and no Docker,
not because it is a good default.

## Quick start

Install and join the tailnet:

```bash
curl -fsSL https://tailscale.com/install.sh | sh
tailscale up --ssh
```

Expose one loopback web UI, one HTTPS port per UI:

```bash
tailscale serve --bg --https=443 http://127.0.0.1:6080
tailscale serve status
```

Verify from another tailnet device:

```bash
curl -fsS --max-time 10 "https://<host>.<tailnet>.ts.net/vnc.html" -o /dev/null -w '%{http_code}\n'
```

`200` means the whole chain works. `502` means the proxy is fine and its target is
dead. `Could not connect` means nothing listens on any address.

## Scripts

- `scripts/remote-access/webgui` — one idempotent command for a headless Firefox desktop
  (Xvfb + Openbox + DBus + Firefox ESR + x11vnc + noVNC).
  Subcommands: `start stop restart status url open fit zoom res reset logs`.
- `scripts/remote-access/exposure-audit.sh` — what listens outside loopback, what Docker publishes,
  what Serve and Funnel currently expose.

## Reading order

For the network itself, [tailscale-audit.md](tailscale-audit.md) covers the Tailscale deployment audit (DERP, latency, ACL model) and the Headscale evaluation.

New to this: [network-model.md](network-model.md) explains why ports fail, then [windows-guest-ports.md](windows-guest-ports.md) covers Windows guest services and [tailscale-access.md](tailscale-access.md) plus [browser-access.md](browser-access.md) cover the two working patterns. In a hurry and something is down: go straight to [troubleshooting.md](troubleshooting.md).

## License

MIT. See [LICENSE](../../LICENSE).
