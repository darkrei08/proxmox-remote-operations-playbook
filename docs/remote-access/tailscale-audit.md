# Tailscale architecture audit and Headscale evaluation

- **Ticket:** HL-50
- **Date:** 2026-12-10
- **Status:** Research complete; recommendation: keep Tailscale
- **Scope:** read-only audit of the existing deployment, plus an evaluation of Headscale. No routes, ACLs, nodes, or software were changed.

## 1. Bottom line

**Keep Tailscale. Do not migrate to Headscale now.**

Headscale would cover the features this deployment actually uses (subnet router, exit node, MagicDNS, split DNS, ACLs/Grants, tags), but it would replace a managed control plane with a single self-operated instance, a database, TLS, authentication, backups, upgrades, and DERP. The case against migration is operational, not functional.

Before touching Headscale, fix three things that matter more:

1. Add a second subnet router on a separate physical host (the returning ThinkCentre).
2. Replace the effective allow-all ACL with least-privilege Grants.
3. Remove or re-authenticate expired devices, and fix the split-DNS targets that point at offline Pi-holes.

| Criterion | Tailscale today | Headscale | Edge |
|---|---|---|---|
| Control-plane availability | Managed service | One instance you operate | Tailscale |
| Data-plane features | Full | Subnet router, exit node, DNS, ACLs, tags supported | Tie for current use |
| Tailscale-specific features | Serve, Funnel, flow logs, posture | Serve/Funnel/flow logs absent; posture limited | Tailscale |
| HA | Managed control plane plus route HA | Route HA; control-plane HA not mature | Tailscale |
| Operational burden | Low | TLS, DB, backups, upgrades, DERP, auth | Tailscale |
| Control-plane sovereignty | SaaS | Self-hosted | Headscale |
| Recovery | Vendor-dependent | Your backups, your outage | Depends |

## 2. Evidence boundary

What was inspected:

- LXC <ts-guest> (`ts1`) on the Proxmox host, including `tailscale version`, `status --json`, `debug prefs`, `debug netmap`, `dns status`, `netcheck`, `debug derp-map`, `serve status`, `funnel status`, `ip route`, `ip -brief addr`, and the `tailscaled` service state.
- Running LXCs on the same Proxmox host for the presence of a `tailscale` binary.
- LXC <pihole1-guest> (`pihole1`) and LXC <herdr-guest> (`herdr`) for service state and preferences.
- Latency probes from `ts1` to two online peers.

What was **not** inspected:

- The Tailscale admin console: ACL source, Grants, OAuth clients, API keys, device approval, key-expiry settings, and DNS ownership.
- The LAN gateway at `<lan-gateway>`: identity (OPNsense or otherwise), firewall rules, and any Tailscale integration.
- The ThinkCentre: not present during the audit.
- Stopped LXCs and VMs, Docker workloads elsewhere, and the TrueNAS host.
- Throughput. Only latency was measured; no bandwidth test was run.

Facts marked **observed** come from the live inspection above. Facts about Headscale and Tailscale HA come from the cited documentation.

## 3. Current architecture

```text
remote client
     |
     |  Tailscale (WireGuard, DERP fallback)
     v
  tailnet
     |
     |-- LXC <ts-guest>  ts1     subnet router + exit node   <-- single data path
     |-- LXC <herdr-guest>  herdr   Tailscale SSH enabled
     |-- LXC <pihole1-guest>  pihole1 tailscaled running, logged out
     `-- 19 peers total, most offline
              |
              v
     <lan-subnet>  LAN
     <secondary-subnet>      advertised by ts1
     <lan-gateway>     gateway / DNS / UPnP
```

### 3.1 Installation

| Item | Observed value |
|---|---|
| Host | LXC <ts-guest>, `ts1`, on the Proxmox host |
| OS | Debian GNU/Linux 13 (trixie) |
| Tailscale | 1.106.4 (`88274021a`) |
| Service | `tailscaled` active and enabled at boot |
| Installation style | Direct in the LXC, systemd; **not Docker** |
| Listen port | 41641 (`/etc/default/tailscaled`) |
| Tailnet identity | Tagged `tag:<tailnet-tag>`; key expiry disabled (`KeyExpiry: null`) |
| Control plane | `https://controlplane.tailscale.com` |

Other running LXCs with Tailscale installed:

- LXC <pihole1-guest> `pihole1`: `tailscaled` active and enabled, but the node is logged out.
- LXC <herdr-guest> `herdr`: `tailscaled` active, Tailscale SSH enabled (`RunSSH: true`).
- All other running LXCs scanned had no Tailscale binary.

### 3.2 Roles and routes

`ts1` is doing two jobs at once:

- **Subnet router** for `<lan-subnet>` and `<secondary-subnet>`.
- **Exit node**: it advertises `0.0.0.0/0` and `::/0`.

Observed preferences on `ts1`:

```json
{
  "RouteAll": true,
  "ExitNodeID": "",
  "CorpDNS": false,
  "RunSSH": false,
  "AdvertiseRoutes": ["0.0.0.0/0", "::/0", "<secondary-subnet>", "<lan-subnet>"]
}
```

`Self.PrimaryRoutes` contains `<secondary-subnet>` and `<lan-subnet>`. No peer has approved subnet routes. Four peers advertise exit-node capability (`0.0.0.0/0`, `::/0` in their `AllowedIPs`), but all four were offline. `ts1` is the only online subnet router and the only online exit-node offer.

`ExitNodeStatus` is `null`: `ts1` is not using an exit node. Whether any client uses `ts1` as its exit node is not visible from this node.

Forwarding is enabled:

```text
net.ipv4.ip_forward = 1
net.ipv6.conf.all.forwarding = 1
```

The Tailscale policy-routing table was empty:

```text
ip route show table 52   # no output
```

That is consistent with no accepted subnet routes from other routers.

### 3.3 DNS

| Item | Observed value |
|---|---|
| MagicDNS | Enabled tailnet-wide |
| `ts1` uses Tailscale DNS | **No** (`CorpDNS: false`); system resolver is `<lan-gateway>` |
| Search domains | `<internal-domain>`, the MagicDNS suffix |
| Split DNS: `<internal-domain>` | `pihole1` and `pihole2` tailnet addresses |
| Split DNS: `ts.net` | Two external resolver addresses |
| Global resolvers | Cloudflare and Quad9 |

`herdr` has `CorpDNS: true`, so DNS behavior differs between nodes.

### 3.4 Serve, Funnel, SSH

- `tailscale serve status`: **No serve config**.
- `tailscale funnel status`: **No serve config**.
- Tailscale SSH is **off** on `ts1` (`RunSSH: false`) and **on** on `herdr` (`RunSSH: true`).

No Proxmox management interface is published through Funnel. That matches the hard constraint.

### 3.5 Connectivity and DERP

Observed from `ts1` with `tailscale netcheck`:

| Item | Result |
|---|---|
| UDP | Works |
| IPv4 | Reachable |
| IPv6 | **No**, although the OS supports it |
| NAT traversal | UPnP, NAT-PMP, PCP all present on the gateway |
| Nearest DERP | Frankfurt, about 40 ms |
| MTU on `tailscale0` | 1280 |

Direct paths work on the LAN:

```text
ping herdr        -> direct via <herdr-host>:41641, 2 ms
ping Windows peer -> DERP(bom), 295-584 ms, direct not established
```

The DERP map contains 29 regions, including two self-hosted regions labeled `<derp-region-1>` and `<derp-region-2>` (self-hosted relay). Their usable latency is unverified.

### 3.6 Effective access policy

The netmap contained **one** packet-filter rule. In substance:

- Sources: the whole Tailscale CGNAT range, `<secondary-subnet>`, `<lan-subnet>`, and the tailnet IPv6 range.
- Destinations: all IPv4 and IPv6 addresses, all ports.
- Protocols: TCP, UDP, ICMP, ICMPv6.

That is an effective allow-all policy between tailnet devices and the routed LANs. The tailnet has three user identities and 19 peers. The admin-console policy source was not available, so this is the effective policy at `ts1`, not a reading of the ACL file itself.

## 4. Findings

### H1. One subnet router and one exit-node offer: the data path has a single point of failure

**Severity:** High · **Confidence:** High (observed)
**Evidence:** Only `ts1` advertises `<lan-subnet>` and `<secondary-subnet>`. The other exit-node peers are offline. Table 52 is empty. `ts1` runs in one LXC on one Proxmox host.

If `ts1`, its LXC, the Proxmox host, or the host's network fails, remote clients lose the route to the LAN. DERP cannot help: it relays tailnet peers, but no peer is advertising the LAN route.

**Fix:** Add the ThinkCentre as a second subnet router on a separate physical host. See section 5.

### H2. Effective allow-all ACL with three users and many devices

**Severity:** High · **Confidence:** High for the effective policy; medium for the admin-console source
**Evidence:** One packet-filter rule allows every tailnet source to every destination on every port and protocol. User count is 3; peer count is 19.

A compromised phone, a stale device, or a shared login gets full access to the Proxmox host, every service on `<lan-subnet>`, and whatever `<secondary-subnet>` exposes. Tags (`tag:<tailnet-tag>`) do not help if the policy does not distinguish them.

**Fix:** Replace the allow-all policy with Grants that name the minimum source, destination, and port for each service. At a minimum, separate:
- operator devices to Proxmox management,
- operator devices to specific LAN services,
- tagged infrastructure to infrastructure,
- no default device-to-LAN access.

Do this in the admin console; it is outside this read-only audit.

### H3. Split DNS points at offline, expired Pi-holes

**Severity:** Medium · **Confidence:** High (observed)
**Evidence:** `<internal-domain>` is routed to `pihole1` and `pihole2`. Both peers are offline. Both have `KeyExpiry` timestamps in the past (one in October 2026, one in November 2026). `pihole1`'s `tailscaled` is running but logged out.

Remote clients that resolve that domain can get dead nameservers, so the failure looks like "the service is down" rather than "DNS is down."

**Fix:** Re-authenticate the Pi-holes or point the split-DNS route at a resolver that is actually online. If both Pi-holes are intentional, make them redundant and monitored, not two copies of the same failure.

### H4. Eight peers have expired keys; the device list is full of stale exit-node offers

**Severity:** Medium · **Confidence:** High (observed)
**Evidence:** Eight user-owned peers have `KeyExpiry` in the past as of 2026-12-10. Several have last-seen times of 90-335 days. Four peers advertise exit-node capability but are offline.

Expired devices cannot reconnect without re-authentication. Stale devices keep their names and IPs and make the exit-node list misleading. They also enlarge the blast radius of the allow-all ACL if any of them comes back.

**Fix:** Remove devices that are gone. Re-authenticate the ones that should return. Set an explicit key-expiry policy: disabled for tagged routers and servers, enabled for user devices.

### H5. `<secondary-subnet>` is advertised but has no specific route on `ts1`

**Severity:** Medium · **Confidence:** Medium (observed route table; gateway behavior unverified)
**Evidence:** `ts1` advertises `<secondary-subnet>`, but its main table contains only `default via <lan-gateway>` and `<lan-subnet>`.

Traffic for `<secondary-subnet>` may still work if the gateway forwards it, but that is an assumption. If the gateway does not, the advertised route is a black hole that looks healthy in Tailscale.

**Fix:** From a remote client, run `tailscale ping` and `traceroute` to a host in `<secondary-subnet>`; on `ts1`, run `ip route get <secondary-net>.x`. If it is not reachable, either add the correct route or stop advertising the prefix.

### H6. Exit-node duty is coupled to the only subnet router

**Severity:** Medium · **Confidence:** High (observed)
**Evidence:** `ts1` advertises `0.0.0.0/0` and `::/0` while also being the only subnet router. `ExitNodeStatus` is null, so no client is using it from `ts1`'s point of view, but the offer is live.

If a client selects `ts1` as its exit node, all of its internet traffic goes through one LXC on one Proxmox host. That couples internet egress availability and capacity to the same component that provides LAN access.

**Fix:** Decide whether exit-node service is needed at all. If it is, prefer a dedicated host (the ThinkCentre) or keep both hosts advertising it for redundancy. Do not leave it as an accidental single point of failure.

### L1. IPv6 is assigned but not reachable end to end

**Severity:** Low · **Confidence:** High (netcheck)
**Evidence:** `netcheck` reports IPv6 unavailable although the OS supports it. Tailnet IPv6 addresses are still assigned, and `ts1` advertises `::/0` as an exit route.

IPv6 traffic will fall back to DERP or fail. This is not urgent if the LAN is IPv4-only, but it makes the `::/0` advertisement misleading.

**Fix:** Either restore IPv6 reachability and test it, or treat the deployment as IPv4-only and document it.

### L2. DERP fallback can be expensive for some peers

**Severity:** Low · **Confidence:** Medium (one peer, one moment)
**Evidence:** The Windows peer had no direct path and relayed through `bom` at 295-584 ms. The nearest DERP is Frankfurt at about 40 ms. Direct LAN traffic was 2 ms.

This is the expected DERP fallback, not a defect. The relay choice is expensive, but it may simply reflect where that peer is. Do not "fix" it by changing DERP configuration without checking the peer's location.

### L3. UPnP is enabled on the gateway

**Severity:** Informational · **Confidence:** High (netcheck)
**Evidence:** The gateway answered UPnP, NAT-PMP, and PCP.

This is useful for direct connections, but UPnP lets LAN hosts request port mappings. It is a LAN security consideration, not a Tailscale-specific bug. Keep it only if other devices rely on it.

## 5. Redundancy plan for subnet routers

The acceptance criterion is a second subnet router on a separate physical host once the ThinkCentre returns. Tailscale supports this directly: multiple subnet routers can advertise the exact same CIDRs, and clients fail over when the active one goes offline. Route selection is active-passive by default, and failover after a primary is taken down can take roughly 15 seconds ([Tailscale HA guide](https://tailscale.com/docs/how-to/set-up-high-availability), [route selection](https://tailscale.com/docs/features/route-selection)).

### Target topology

| Host | Physical failure domain | Advertises | Role | Key expiry |
|---|---|---|---|---|
| Proxmox LXC <ts-guest> `ts1` | Proxmox host | `<lan-subnet>`, `<secondary-subnet>`, exit | Primary | Disabled (tagged) |
| ThinkCentre | Separate physical host | Exact same CIDRs; exit optional | Standby / second path | Disabled (tagged) |

The prefixes must match exactly. `<secondary-subnet>` on one router and `<secondary-subnet>/16` on the other do not fail over for each other ([route injection](https://tailscale.com/docs/reference/route-injection)).

### Steps

1. **Prepare the ThinkCentre.** Install Tailscale, enable IPv4 and IPv6 forwarding, and join with a tagged, non-expiring auth key (for example `tag:<tailnet-tag>` or a dedicated `tag:router`).
2. **Advertise the same routes.** Use `tailscale set --advertise-routes=<lan-subnet>,<secondary-subnet>`. Add `--advertise-exit-node` only if exit-node service should be redundant.
3. **Do not enable `--accept-routes` on either router.** Otherwise the standby can route through the primary instead of using its own LAN interface ([Tailscale HA guide](https://tailscale.com/docs/how-to/set-up-high-availability)).
4. **Approve both.** In the admin console, approve the routes for both nodes. Confirm both show the prefixes in `tailscale status --json` under `Self.PrimaryRoutes`.
5. **Test failover from outside the LAN.** Start a continuous ping to a LAN host through the tailnet. Stop `tailscaled` on `ts1`. Confirm traffic moves to the ThinkCentre within about 15 seconds. Restart `ts1` and confirm both are healthy again.
6. **Test the reverse.** Stop the ThinkCentre's `tailscaled`; `ts1` must still carry traffic.
7. **Record the recovery commands.** The exact `tailscale up`/`set` line, route approvals, and the auth-key location belong in this document or the runbook.

### Decisions to make before implementation

- **Keep or drop the exit-node offer on `ts1`.** It is currently unused from `ts1`'s perspective. Moving it to the ThinkCentre, or advertising it from both, reduces coupling. This changes routes, so it needs explicit approval.
- **Whether `<secondary-subnet>` is real.** Do not replicate a route that is not reachable. Verify H5 first.
- **Whether the ThinkCentre is always on.** A standby that is off is not a standby. If it is intermittent, use it as a secondary path but do not claim HA.

## 6. Headscale evaluation

### 6.1 What Headscale is

Headscale is an open-source, self-hosted implementation of the Tailscale control plane. Tailscale clients connect to it instead of Tailscale's coordination server. It is aimed at personal use and small organizations, not at reproducing every Tailscale SaaS feature ([Headscale documentation](https://headscale.net/stable/)).

### 6.2 Feature parity

| Capability | Headscale status | Relevance here |
|---|---|---|
| Subnet routers | Supported; routes approved with `headscale nodes approve-routes` | Required |
| Exit nodes | Supported; advertise `0.0.0.0/0`, `::/0`, approve, select | Currently offered |
| MagicDNS | Supported | Used |
| Split DNS | Supported: global/restricted nameservers, search domains, extra records | Used |
| ACLs and Grants | Both supported; Grants recommended | Required, currently allow-all |
| Tags | Supported via auth keys, `--advertise-tags`, CLI, API | Used (`tag:<tailnet-tag>`) |
| Route HA | Supported; default probe 10 s, timeout 5 s | Relevant to redundancy |
| Serve | Not supported | Not used on `ts1` |
| Funnel | Not supported | Must not be used for Proxmox |
| Flow logs | Not supported | Not used |
| Multiple tailnets | Not supported; single-tailnet design | One tailnet today |
| OIDC groups in ACLs | Not supported | Not used today |
| Posture rules, IP sets | Unsupported or limited | Not used today |
| Client versions | Must track Tailscale client changes; v0.29.8 requires clients ≥ 1.80.0 | Current clients are 1.106.4 |

Sources: [features](https://headscale.net/stable/about/features/), [routes](https://headscale.net/stable/ref/routes/), [ACLs](https://headscale.net/stable/ref/acls/), [tags](https://headscale.net/stable/ref/tags/), [release notes](https://github.com/juanfont/headscale/releases).

**Assessment:** Headscale would cover every Headscale-relevant feature this deployment currently uses. The missing features (Serve, Funnel, flow logs, multiple tailnets, OIDC groups, posture) are not in use. Feature parity is therefore not the reason to stay on Tailscale.

### 6.3 Compatibility and upgrade burden

- The current Tailscale clients are 1.106.4. Headscale v0.29.8 requires clients 1.80.0 or newer, so the clients are compatible today.
- Headscale must track Tailscale client releases. A client auto-update can outrun the control plane; pinning client versions or delaying updates becomes part of operations.
- Headscale releases include database migrations. Upgrade procedure is: read release notes, back up SQLite, upgrade, verify, and keep a rollback binary.
- Tailscale upgrades the control plane for you; clients update themselves unless pinned.

### 6.4 Security

Headscale moves the trust boundary onto your infrastructure:

- You own TLS certificates and renewal.
- You own OIDC or other authentication, and its client secrets.
- You own database access, backups, and encryption at rest.
- You own DERP servers or the DERP map, including STUN exposure.
- You own patching and vulnerability response for the control plane.

That can be better for sovereignty and worse for security if the operator is not prepared to run it. Tailscale's control plane is a managed dependency, but it is also someone else's on-call rotation.

### 6.5 Availability and recovery

Headscale supports **route HA**, not mature control-plane HA. Multiple routers can advertise overlapping routes and Headscale probes them (default 10 s interval, 5 s timeout) ([configuration reference](https://headscale.net/development/ref/configuration-options/)). Running multiple Headscale replicas behind a load balancer is not a mature production architecture: replicas may only load the node list at startup and return "unknown node" for new clients until restarted ([issue 3278](https://github.com/juanfont/headscale/issues/3278)). The broader multi-replica request is marked "not planned" ([issue 2695](https://github.com/juanfont/headscale/issues/2695)).

The current configuration documentation recommends **SQLite**, with PostgreSQL supported for legacy deployments only ([configuration reference](https://headscale.net/development/ref/configuration-options/)).

Practical recovery model:

- One Headscale instance, supervised by systemd or a container.
- SQLite with WAL, regular backups, and a tested restore.
- Config, private keys, DERP keys, and TLS material backed up separately.
- Treat the control plane as recoverable, not highly available.
- Keep redundant subnet/exit routers if data-path availability matters.

A lost control plane without backups means re-registering nodes. That is a bigger outage than a Tailscale SaaS incident, because only you can fix it.

### 6.6 Cost and effort

Tailscale has a free tier and paid plans; Headscale itself is free, but it needs a VPS or LAN host, a domain, TLS, backups, monitoring, and operator time. For this deployment, the savings are not obvious unless the Tailscale plan becomes expensive or self-hosting becomes a requirement.

### 6.7 Would Headscale be justified?

**Not today.** The reasons:

1. Tailscale is working, and the constraint says not to migrate away from working Tailscale only to maximize self-hosting.
2. The current pain points (single router, allow-all ACL, stale devices, DNS targets) are deployment hygiene. Headscale does not fix any of them. In fact, a self-hosted control plane adds another thing that can be down.
3. Headscale's control plane is a single-instance design for practical purposes. It is not more available than Tailscale SaaS.
4. The missing Headscale features are not used, so there is no feature forcing function either way.

**Revisit Headscale only if one of these becomes true:**

- The control plane must be self-hosted for a stated compliance, privacy, or sovereignty reason.
- Tailscale pricing or account limits become a real constraint.
- You want to run the control plane and DERP entirely on infrastructure you own, and you are prepared to operate and restore it.
- You need control-plane behavior that Tailscale does not expose.

If that happens, migrate deliberately:

1. Stand up Headscale with TLS, OIDC, SQLite, and backups.
2. Write the Grants policy before moving any device.
3. Re-register one test device, approve its routes, and verify DNS.
4. Move routers first, then user devices.
5. Keep a documented rollback path: re-authenticate to Tailscale.
6. Expect the MagicDNS suffix and device identity to change. Do not promise zero-downtime migration.

## 7. Verification checklist

Use this after any change to the routers or ACLs:

- [ ] `tailscale status --json | jq '.Self.PrimaryRoutes'` shows both LAN prefixes on both routers.
- [ ] From an external network, a LAN host is reachable with `tailscale ping`.
- [ ] With `ts1` stopped, the same host is still reachable through the ThinkCentre within ~15 s.
- [ ] With the ThinkCentre stopped, `ts1` still carries traffic.
- [ ] Proxmox management is reachable only from authorized devices.
- [ ] `tailscale serve status` and `funnel status` on `ts1` still show no Proxmox exposure.
- [ ] `pihole1`/`pihole2` split-DNS targets are online, or the split route is removed.
- [ ] No peer has an expired key unless it is intentionally retired.
- [ ] `ip route get <secondary-net>.x` on `ts1` uses the intended path.
- [ ] IPv6 behavior is either tested or documented as unsupported.

## 8. Open questions

1. Is `<lan-gateway>` OPNsense, and does it run any Tailscale plugin? Not verified.
2. Are there OAuth clients or API keys in the Tailscale admin console? Not verified.
3. Who uses the exit-node capability, and from which devices? Not visible from `ts1`.
4. Is the `ts.net` split-DNS route intentional? It overlaps the MagicDNS parent domain and should be confirmed.
5. What are the intended roles of the three user identities? The allow-all ACL does not distinguish them.
6. Is `<secondary-subnet>` actually reachable through the gateway? Unverified.

## 9. Sources

**Live inspection:** `tailscale version`, `status --json`, `debug prefs`, `debug netmap`, `dns status`, `netcheck`, `debug derp-map`, `serve status`, `funnel status`, `ip route`, `ip -brief addr`, `systemctl is-active tailscaled`, `pct exec` scans on the Proxmox host, 2026-12-10.

**Tailscale:**

- [Set up subnet-router high availability](https://tailscale.com/docs/how-to/set-up-high-availability)
- [Route injection](https://tailscale.com/docs/reference/route-injection)
- [Route selection](https://tailscale.com/docs/features/route-selection)

**Headscale:**

- [Headscale documentation](https://headscale.net/stable/)
- [Features and compatibility](https://headscale.net/stable/about/features/)
- [Routes: subnet routers, exit nodes, HA](https://headscale.net/stable/ref/routes/)
- [ACLs and Grants](https://headscale.net/stable/ref/acls/)
- [Tags](https://headscale.net/stable/ref/tags/)
- [Configuration reference](https://headscale.net/development/ref/configuration-options/)
- [Releases](https://github.com/juanfont/headscale/releases)
- [Issue 3278: multi-replica node-list loading](https://github.com/juanfont/headscale/issues/3278)
- [Issue 2695: multi-replica HA request](https://github.com/juanfont/headscale/issues/2695)
