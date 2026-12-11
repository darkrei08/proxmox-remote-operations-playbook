# 2. Reaching services over Tailscale: Serve, Funnel, Services, relays

What is this page for: making a web page or service on a machine reachable,
and understanding the path it takes. Start with the table; commands follow.

| You want | Use | Who can open it | Documented at |
|---|---|---|---|
| my other devices open this page | Serve | tailnet only | step 1 below |
| anyone on the internet opens this page | Funnel | everybody | Funnel section |
| the address stays fixed even if I replace the machine | Services | tailnet | Services section |
| check why a device is slow | relays (`netcheck`, `ping`) | n/a | Relays section |
| reach a whole LAN segment through one host | subnet router | tailnet | Subnet/exit section |
| send my internet traffic out through one device | exit node | tailnet choice | Subnet/exit section |

One page per HTTPS port, always. (Path prefixes break web consoles: the page
loads its assets and opens its WebSocket against absolute paths such as
`/app/`, `/vnc.html`, or `/websockify`, which resolve outside any prefix. A
prefix is fine for a plain HTTP API, never for a console.)

## Step 1: Serve — publish to my devices only

What it is: Tailscale terminates TLS with the tailnet certificate on the
tailnet interface only, and forwards to a local target on the same host.
Nothing goes to the internet.

Requirements: HTTPS certificates enabled for the tailnet (admin console, DNS
page). The `*.ts.net` certificate is provisioned automatically.

### Publish, check, remove

What to do, in order: publish → check from another device → remove when done.
`off` removes the mapping; it does not pause it, and there is no `on`. To
re-add, repeat the publish command. `tailscale serve reset` removes every
mapping on the host.

```bash
tailscale serve --bg --https=443 http://127.0.0.1:6080
tailscale serve --bg --https=8787 http://127.0.0.1:8787
tailscale serve status
tailscale serve --https=443 off
```

`--bg` makes the configuration persist across `tailscaled` restarts. The mapping lives
in `tailscaled`'s state, not in a file you edit.

Output looks like:

```text
https://host.tailnet.ts.net (tailnet only)
|-- / proxy http://127.0.0.1:6080

https://host.tailnet.ts.net:8787 (tailnet only)
|-- / proxy http://127.0.0.1:8787
```

The `on` trap, for completeness: `tailscale serve --https=443 on` does not
re-enable anything; it fails with `non-localhost target "http://on" must
include a scheme`. Repeat the publish command instead.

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

## Funnel — publish to the whole internet

What it is: the same host, one public HTTPS address. Anyone on the internet
can open it. Use it deliberately for a specific public endpoint, never as a
shortcut for "make the UI reachable"; inside my own devices, Serve is the
answer.

Requirements (all plans, personal tailnets included; feature still beta):
Tailscale v1.38.3 or later, MagicDNS on, HTTPS certificates for the tailnet,
and a Funnel permission in the tailnet policy (`nodeAttrs`). First run opens
an approval flow that provisions the certificate and the policy attribute.
Only ports 443, 8443, and 10000 may be published, always over TLS, always on
the `*.ts.net` hostname.

```bash
tailscale funnel 3000               # public HTTPS on 443 in front of local 3000
tailscale funnel status
tailscale funnel 3000 off           # remove the mapping (off removes, as with Serve)
```

## Services — an address that outlives the machine

What it is: a named resource with its own identity in the tailnet. Clients
connect to `https://<service>.<tailnet>.ts.net` and Tailscale routes to
hwhichever hosts advertise that Service. Replacing or renaming the machine
does not change bookmarks. One host gains only the stable name; several
hosts can advertise the same Service (Tailscale spreads connections).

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

## Relays — what happens when devices cannot talk directly

What it is: when two devices cannot connect directly, traffic takes a slower
but still encrypted detour. Order tried:

1. **Direct** UDP (WireGuard, no middleman). Fastest; needs a workable NAT path.
2. **Peer relay**: another device of mine forwards the traffic.
3. **DERP relay**: Tailscale's hosted relays. Always available as last resort;
   also used for coordination and the first NAT-traversal attempt before the
   upgrade to direct. Slower; WireGuard keys never leave the devices, so the
   relay sees only ciphertext plus metadata/timing.

```bash
tailscale netcheck        # NAT type, DERP latency map, UDP reachability
tailscale ping <peer>     # the path actually in use right now
tailscale status          # per device: direct / peer-relay / relay
```

Observed here, 2026-12-11: herdr to the office Windows PC is DERP-only
(~68 ms, `direct connection not established`). That works; it is not a fault.
SSH and tunnels run fine over it. Consider a peer relay or a port forward
only if latency or throughput becomes the actual problem. Diagnose "slow" as
path type first, firewall second.

## Subnet routers and exit nodes — routes you opt into

What they are: a host advertises a route, an admin approves it in the console,
and a client selects it. Neither is on by default.

### Subnet router — reach a whole LAN segment through one host

```bash
# Linux host on the LAN (IP forwarding first):
sudo sysctl -w net.ipv4.ip_forward=1 net.ipv6.conf.all.forwarding=1
sudo tailscale set --advertise-routes=192.168.1.0/24
# console: Machines -> Edit route settings -> approve; policy must allow the route
# client:
sudo tailscale set --accept-routes
```

Reaches only the advertised segment, never general internet traffic. This
deployment's audit (see [architecture audit](tailscale-audit.md)) flags the
single subnet router as a resilience item: add a second one on a separate
physical host before depending on it.

### Exit node — send my internet traffic out through a chosen device

```bash
sudo tailscale set --advertise-exit-node
# console: approve the exit node
sudo tailscale set --exit-node=<exit-node-tailscale-ip> --exit-node-allow-lan-access=true
```

`--exit-node-allow-lan-access=true` keeps my own LAN reachable while internet
traffic egresses via the exit node. Exit nodes and subnet routes compose: a
client may accept routes and use an exit node at once.

## Policy (ACLs / Grants) gates all of the above

In plain words: being in the network is never enough by itself. Services need
a grant, Funnel needs its permission, Tailscale SSH needs a rule, routes need
approval plus a policy allow. Replace the effective allow-all posture with
least-privilege grants per destination (flagged in the
[architecture audit](tailscale-audit.md)). Treat policy changes as code
changes: review them, test from a second device, and re-check
`tailscale status` path types after.

## Tailscale SSH — keyless login, Linux/macOS servers only

What it is: log in to a Linux or macOS machine with no key files and no
`sshd` of your own: Tailscale authenticates you, the tailnet policy decides
who may connect, and Tailscale checks the host key itself.

- **Client**: any OS. `tailscale ssh user@host` resolves the MagicDNS name and
  checks the destination's SSH host key against the key the node advertises.
- **Server**: Linux and macOS only, enabled with `tailscale set --ssh`.

```bash
# on the Linux/macOS server:
sudo tailscale set --ssh
# from anywhere:
tailscale ssh <USER>@<host>
```

Windows has no Tailscale SSH server: `tailscale set --ssh` answers
`The Tailscale SSH server is not supported on windows` (verified on the
office PC, 2026-12-11). The client symptom is `No ED25519 host key is known
... strict checking`, because the node advertises no SSH host key (`RunSSH`
empty in `tailscale status --json`). Against a Windows peer that error is
expected, not a fault to debug: do not restart services or relax
`StrictHostKeyChecking` for it.

### To a Windows PC: plain OpenSSH over the tailnet

Run the Microsoft OpenSSH Server on the Windows host as usual, reach it at
its Tailscale address, and let OpenSSH do the authentication:

```bash
ssh -i ~/.ssh/id_ed25519_to_windows -o IdentitiesOnly=yes '<WINDOWS_USER>@<WINDOWS_TAILSCALE_IP>'
```

That exact command was verified live 2026-12-11 (Windows 10.4 `sshd`, key in
`administrators_authorized_keys`). Full procedure:
[SSH key access, Step 7](ssh-key-access.md#step-7-windows-as-a-server-inbound-and-remoteforward);
failure modes: [troubleshooting table](ssh-key-access.md#troubleshooting).
For the full per-platform picture (every OS, keys, tunnels, backup), start at
the [master cheat sheet](master-cheat-sheet.md).

## Sources

Retrieved 2026-12-11 unless noted as local checks.

1. Tailscale docs: Serve/Funnel/Services
   (<https://tailscale.com/docs/features/tailscale-funnel>), connection types and
   peer relays (<https://tailscale.com/docs/reference/connection-types>,
   <https://tailscale.com/docs/features/peer-relay>), subnet routers
   (<https://tailscale.com/docs/features/subnet-routers/how-to/setup>), exit nodes
   (<https://tailscale.com/docs/features/exit-nodes/how-to/setup>).
2. Tailscale SSH / SSH over Tailscale:
   <https://tailscale.com/docs/features/tailscale-ssh>,
   <https://tailscale.com/docs/reference/ssh-over-tailscale>; live check
   2026-12-11 on the office PC (`tailscale set --ssh` unsupported response,
   DERP-only path to herdr).
