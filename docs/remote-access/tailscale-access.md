# 2. Reaching services over Tailscale: Serve and Services

Two different problems, two different tools.

- **Serve** answers "publish this port of this host on my tailnet, with TLS".
- **Services** answer "give this application a name that does not belong to a host".

Use Serve for one machine. Use Services when the name must outlive the machine, or
when several machines serve the same application.

## Tailscale Serve

Serve terminates TLS with the tailnet certificate, listens on the tailnet interface
only, and forwards to a target on the same host. Nothing is published to the internet.

Requirements: HTTPS certificates enabled for the tailnet (admin console, DNS page).
The `*.ts.net` certificate is provisioned automatically.

### One port per UI

```bash
tailscale serve --bg --https=443 http://127.0.0.1:6080
tailscale serve --bg --https=8787 http://127.0.0.1:8787
tailscale serve status
```

```text
https://host.tailnet.ts.net (tailnet only)
|-- / proxy http://127.0.0.1:6080

https://host.tailnet.ts.net:8787 (tailnet only)
|-- / proxy http://127.0.0.1:8787
```

`--bg` makes the configuration persist across `tailscaled` restarts. The mapping lives
in `tailscaled`'s state, not in a file you edit.

### Why not one port with path prefixes

```bash
# do not do this for web consoles
tailscale serve --bg --https=443 --set-path=/vnc http://127.0.0.1:6080
```

A web console loads its assets and opens its WebSocket against absolute paths
(`/app/`, `/vnc.html`, `/websockify`). Behind a prefix both resolve outside it and the
page half-loads. Path prefixes are fine for plain HTTP APIs that already live under a
base path; they are not fine for noVNC, websockify, or anything that computes URLs from
`window.location`.

Give each console its own HTTPS port. There is no cost beyond a line in the config.

### The `off` trap

```bash
tailscale serve --https=443 off     # removes the handler
```

It removes, it does not pause. There is no `on`:

```text
error: failed apply web serve: non-localhost target "http://on" must include a scheme
```

Recreate the mapping by repeating the original command. `tailscale serve reset` removes
every mapping on the host.

### Plain TCP instead of HTTPS

When you do not want TLS termination, or the protocol is not HTTP:

```bash
tailscale serve --bg --tcp=6080 tcp://127.0.0.1:6080
```

The service is then reachable at `http://100.x.y.z:6080`, in clear text inside the
tailnet. Acceptable for a personal tailnet, not for anything shared.

### Verify

```bash
ss -tlnp 'sport = :443'          # tailscaled listening on the tailnet address
tailscale serve status           # mapping targets the port that is really open
curl -fsS --max-time 5 http://127.0.0.1:6080/ -o /dev/null -w '%{http_code}\n'
```

Then, from another device on the tailnet:

```bash
curl -fsS --max-time 10 https://host.tailnet.ts.net/ -o /dev/null -w '%{http_code}\n'
```

## Tailscale Services

A Service is a named resource with its own identity in the tailnet. Clients connect to
`https://<service>.<tailnet>.ts.net` and Tailscale routes to whichever hosts currently
advertise that Service. The name is decoupled from the machine, so replacing,
renaming, or load-balancing hosts does not change your bookmarks.

The result is that you stop bookmarking `IP:port`. You bookmark one name per
application.

### What it costs you

A Service is not a one-liner in a personal tailnet. Before it works you need:

1. **A tagged advertising host.** The node that advertises must carry a tag, because a
   Service has no user identity of its own. Either join with an auth key created with
   `--advertise-tags=tag:server`, or convert:

   ```bash
   tailscale up --advertise-tags=tag:server
   ```

   Tagged nodes are not "your device" for ACL purposes any more, and cannot be used
   with some user-only features. Decide that deliberately.

2. **The Service defined in the admin console**, with its endpoints.

3. **Approval of the advertisement.** Administrators approve or deny new Service hosts,
   exactly like subnet routes. Auto-approval is a policy keyed on services and tags:

   ```json
   {
     "autoApprovers": {
       "services": {
         "svc:web-server": ["tag:server"]
       }
     }
   }
   ```

4. **A grant so clients can reach it.** Being on the tailnet is not enough:

   ```json
   {
     "grants": [
       {
         "src": ["autogroup:member"],
         "dst": ["svc:web-server"],
         "ip": ["tcp:443"]
       }
     ]
   }
   ```

### Advertise

```bash
tailscale serve --service=svc:web-server --https=443 127.0.0.1:8080
tailscale serve status
```

Reachable at `https://web-server.<tailnet>.ts.net`.

Multiple endpoints and paths are allowed, same syntax as Serve:

```bash
tailscale serve --service=svc:web-server --https=443 8080
tailscale serve --service=svc:web-server --https=443 --set-path /api 8081
tailscale serve --service=svc:web-server --http=80 3000
```

### Replicas

Several hosts can advertise the same `svc:web-server`. Tailscale spreads connections
across the available hosts, which is the reason Services exist at all. A single host
gains only the stable name.

### Remove safely

Drain first, so open connections are not cut mid-flight, then remove the endpoint:

```bash
tailscale serve drain svc:web-server
tailscale serve --service=svc:web-server --https=443 off
tailscale serve clear svc:web-server
```

Removing an endpoint before draining abruptly ends every connection to it.

### Configuration file mode

For many endpoints, use `serveconfig.json` and advertise in two steps: write the
config, then `tailscale serve advertise svc:<service-name>`. This is the only mode that
lets you configure several endpoints in one atomic change.

### Automating it per container

Tools such as DockTail watch Docker labels and create or update Services as containers
come and go, so a `docker compose down/up` cycle keeps the DNS names correct. They are
a controller, not a per-container sidecar: one process, no image change. Worth it when
you run more than a handful of containers; unnecessary for three.

### Verify

```bash
tailscale status --json | jq '.Self.CapMap'      # capability advertisement
tailscale serve status                           # configured endpoints
```

In the admin console, the Service appears under **Advertised** with its endpoints. If
the advertisement is pending approval, it is not reachable yet.

## Choosing between them

| | Serve | Services |
|---|---|---|
| Name | `<host>.<tailnet>.ts.net` | `<service>.<tailnet>.ts.net` |
| Survives replacing the host | no | yes |
| Multiple backends | no | yes |
| Prerequisites | HTTPS certificates | tag, Service definition, approval, grant |
| Setup effort | one command | four steps, admin console involved |
| Right for | one homelab host | replicated or rotating hosts |

For a single host, Serve per port is the correct answer and Services are ceremony. Add
Services the day you have a second machine serving the same thing, or the day you get
tired of re-pointing bookmarks after a host rename.

## Tailscale SSH section

## Tailscale SSH: servers only on Linux and macOS

`tailscale ssh` has two halves with different support:

- **Client**: any OS. `tailscale ssh user@host` resolves the MagicDNS name and
  checks the destination's SSH host key against the key the node advertises to
  the coordination server.
- **Server**: Linux and macOS only. Enable with `tailscale set --ssh`; the
  tailnet policy then decides who may connect, and no OpenSSH server or key
  files are needed on that host.

On Windows there is no Tailscale SSH server: `tailscale set --ssh` answers
`The Tailscale SSH server is not supported on windows` (verified on the office
PC, 2026-12-11). The client symptom is `No ED25519 host key is known ...
strict checking`, because the node advertises no SSH host key (`RunSSH` empty
in `tailscale status --json`). That error against a Windows peer is expected,
not a fault to debug: do not restart services or relax
`StrictHostKeyChecking` for it.

### SSH to a Windows peer: plain OpenSSH over the tailnet

Run the Microsoft OpenSSH Server on the Windows host as usual, reach it at its
Tailscale address, and let OpenSSH do the authentication. Full procedure:
[SSH key access, Step 7](ssh-key-access.md#step-7-windows-as-a-server-inbound-and-remoteforward).
Short form from a Linux/macOS client:

```bash
ssh -i ~/.ssh/id_ed25519_to_windows -o IdentitiesOnly=yes '<WINDOWS_USER>@<WINDOWS_TAILSCALE_IP>'
```

For the full per-platform picture (every OS, keys, tunnels, backup), start at
the [master cheat sheet](master-cheat-sheet.md).

That exact command was verified live 2026-12-11 (Windows 10.4 `sshd`, key in
`administrators_authorized_keys`). Expected failure modes and fixes are in the
[troubleshooting table](ssh-key-access.md#troubleshooting).

### When `tailscale ssh` is the right tool

Use it for Linux/macOS servers where you do not want to manage `sshd`, keys,
or `authorized_keys` at all: policy decides access, Tailscale checks the
host key itself. Keep plain SSH for Windows peers and anywhere you already
run your own `sshd`.

Sources: Tailscale, "Tailscale SSH" and "SSH over Tailscale"
(<https://tailscale.com/docs/features/tailscale-ssh>,
<https://tailscale.com/docs/reference/ssh-over-tailscale>); live check
2026-12-11 on the office PC (`tailscale set --ssh` unsupported-on-Windows
response).

## Funnel: the same host, reachable from the internet

Funnel differs from Serve in exactly one way that matters: anyone on the
internet can reach it. Use it deliberately, for a specific public endpoint,
never as a shortcut for "make the UI reachable".

```bash
tailscale funnel 3000               # public HTTPS on 443 in front of local 3000
tailscale funnel status
tailscale funnel 3000 off           # remove the mapping (off removes, as with Serve)
```

Requirements (all plans, personal tailnets included; feature still beta):
Tailscale v1.38.3 or later, MagicDNS on, HTTPS certificates for the tailnet,
and a Funnel permission in the tailnet policy (`nodeAttrs`). First run opens
an approval flow that provisions the certificate and the policy attribute.
Only ports 443, 8443, and 10000 may be published, always over TLS, always on
the `*.ts.net` hostname. If the content should stay inside the tailnet, use
Serve instead; Funnel is not a wider Serve.

## Relays: how peers reach each other when direct fails

 every pair of tailnet devices tries paths in this order:

1. **Direct** UDP (WireGuard, no relay). Fastest; needs a workable NAT path.
2. **Peer relay**: another device in your tailnet forwards the traffic. Used
   when direct fails but a third advertised device can bridge.
3. **DERP relay**: Tailscale's hosted relays. Always available as the last
   resort; also used for coordination and initial NAT traversal before the
   upgrade to direct is attempted. Slower, and traffic still passes through
   encrypted end-to-end (WireGuard keys never leave the devices), but the
   relay sees metadata and timing.

Diagnostics:

```bash
tailscale netcheck        # NAT type, DERP latency map, UDP reachability
tailscale ping <peer>     # prints the live path type and latency per hop outcome
tailscale status          # per-peer: direct / peer-relay / relay
```

Observed on this tailnet, 2026-12-11: herdr to the office Windows PC is
DERP-only (~68 ms, `direct connection not established`). That is a working
configuration, not a fault: SSH and tunnels run fine over it. Consider a peer
relay or a port-forward only if latency or throughput becomes the problem.
Diagnose "slow" as path type first, firewall second.

## Subnet routers and exit nodes

Both are advertised routes a client opts into. Advertise on the host, approve
in the admin console, then select on the client.

### Subnet router (reach a LAN segment)

```bash
# Linux host on the LAN (IP forwarding first):
sudo sysctl -w net.ipv4.ip_forward=1 net.ipv6.conf.all.forwarding=1
sudo tailscale set --advertise-routes=192.168.1.0/24
# console: Machines -> Edit route settings -> approve; policy must allow the route
# client:
sudo tailscale set --accept-routes
```

The subnet router reaches only the advertised segment, never general
internet traffic. This deployment's audit (see [architecture audit](tailscale-audit.md))
flags the single subnet router as a resilience item: add a second one on a
separate physical host before depending on it.

### Exit node (route internet traffic through a chosen host)

```bash
sudo tailscale set --advertise-exit-node
# console: approve the exit node
sudo tailscale set --exit-node=<exit-node-tailscale-ip> --exit-node-allow-lan-access=true
```

`--exit-node-allow-lan-access=true` keeps the client's own LAN reachable
while its internet traffic egresses via the exit node. Exit nodes and subnet
routes compose: a client may accept routes and use an exit node at once.

## Policy: ACLs and Grants gate all of the above

Serve, Funnel, Services, subnet routes, exit nodes, and Tailscale SSH all
 ultimately answer to the tailnet policy. Being on the tailnet is never
sufficient by itself: Services need a grant, Funnel needs its `nodeAttrs`
permission, Tailscale SSH needs an SSH rule, routes need approval plus a
policy allow. Replace the effective allow-all posture with least-privilege
grants per destination (flagged in the [architecture audit](tailscale-audit.md)).
Treat policy changes as code changes: review them like config, test from a
second device, and re-check `tailscale status` path types after.
