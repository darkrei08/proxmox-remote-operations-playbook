# DNS architecture: current state, target and automation

Ticket: GitHub issue #47 (Wayfinder HL-40). Status: research and architecture only.
No DNS service was migrated, restarted or reconfigured.

Evidence sources: [service-dependency-graph.md](service-dependency-graph.md) (live
probes from `<docker-host>`, 2026-12-10), [docker-inventory.md](docker-inventory.md),
and the upstream repositories cited per section. Private addresses and hostnames are
placeholders; container and service names are kept as observed.
Interim step (#81): the 2026-12-11 re-probe in [dns-secondary-resolver-evidence.md](dns-secondary-resolver-evidence.md) supersedes the two-instance claim below (`pihole2` absent, `<dns-secondary>` a dead address) and gates the smallest fix plus the isolated Technitium pilot; no DNS configuration was changed.

## Bottom line

Keep Pi-hole running while the redundancy is repaired, then move to Technitium with
its native clustering and `dnsweaver` for record automation. The current setup is not
redundant: only one resolver answers, the configured secondary does not, and the
AdGuard web UIs are unreachable (their DNS role is `NOT VERIFIED`).

## Current state

```text
clients / Docker daemon
        |
        v
  <dns-primary>  (only answering resolver)
        ^
        | configured but not answering
  <dns-secondary>

  adguard1 / adguard2   UI unreachable (TCP/443 closed)
  DoH route :8053       no listener
  adguardhome-sync      container dormant
  pihole1 / pihole2     two instances, sync NOT VERIFIED
```

| Component | Observed | Evidence |
|---|---|---|
| `<dns-primary>` | The only resolver answering queries | `resolv.conf`; `dig` answered |
| `<dns-secondary>` | Configured in the Docker daemon, does not answer, TCP/53 closed | `daemon.json`; `dig` timeout |
| `adguard1`, `adguard2` | Traefik targets, TCP/443 closed, HTTP 000 | probe from `<docker-host>` |
| DoH route | Router exists, no listener on `:8053` | Traefik API; dead route |
| `adguardhome-sync` | Container dormant, no synchronization running | `docker ps -a`, service graph |
| Pi-hole instances | Two exist (`pihole1`, `pihole2`), no verified sync | service graph |

Consequences:

- Name resolution on the Docker host has one real server. If it fails, pulls and
  service discovery fail.
- Two resolvers on the same Proxmox host would protect against a service crash, not
  against a hypervisor or host failure.
- The dead DoH route and the unreachable AdGuard UIs make the dashboard misleading.

## Options

| Option | Strength | Weakness | Verdict |
|---|---|---|---|
| Keep Pi-hole as is | No change | Not redundant today | Only as the interim |
| Two Pi-hole instances + sync tool | Familiar UI | Needs a sync tool and a VIP or client-side failover; drift is the failure mode | Acceptable interim |
| Independent redundant resolvers (two clients, two servers) | Simple | Clients must fail over; inconsistent answers | Possible |
| Keepalived/VRRP in front of two resolvers | One address | Another daemon and a split-brain mode | Only if a shared VIP is required |
| Technitium, native clustering/catalog replication | Built-in zone replication, no VRRP | Migration cost | Target |
| Technitium primary + secondary zones | Simpler than a cluster | Manual or catalog-managed secondary zones | Fallback if clustering misbehaves |
| Wildcard internal DNS | Fewer records | Hides typos and over-answers | Not as the primary model |

Technitium replicates configuration and catalog zones between clustered nodes, and
secondary zones can be catalog members since v14.3
([Technitium DNS Server changelog](https://github.com/TechnitiumSoftware/DnsServer/blob/master/CHANGELOG.md)).
That removes the need for a separate sync daemon or a VRRP address for the common
case.

## Record automation

| Project | What it does | Status |
|---|---|---|
| [`dnsweaver`](https://github.com/maxfield-allison/dnsweaver) | Watches Docker/Swarm/Kubernetes sources and creates, updates and removes DNS records; understands Traefik `Host()` labels and `dnsweaver.*` labels; supports Technitium, split-horizon and several providers | Current choice |
| [`technitium-companion`](https://github.com/maxfield-allison/technitium-companion) | Earlier Docker/Traefik to Technitium automation | Archived and deprecated upstream in favour of `dnsweaver`; do not deploy new |
| [`docktail`](https://github.com/marvinvr/docktail) | Turns Docker labels into Tailscale Services/Funnels | Complementary: Tailscale exposure, not DNS records |
| [Technitium-DNS-Companion](https://github.com/Fail-Safe/Technitium-DNS-Companion) (Fail-Safe) | Multi-node administration UI | Optional; native clustering covers replication, the companion only adds administration |

Recommended flow:

```text
container labels (Traefik Host / dnsweaver.*)
        -> dnsweaver
        -> Technitium primary
        -> native catalog replication
        -> Technitium secondary
```

## Target architecture

1. **Interim, no migration:** restore a second working resolver or remove the dead
   one from `daemon.json`; delete or fix the dead DoH route; stop or fix
   `adguardhome-sync` so it does not pretend to sync. This is a small change with an
   obvious rollback (the old `daemon.json` and the old containers).
2. **Target:** one Technitium primary on the Proxmox host and one secondary on a
   second physical host (the ThinkCentre when it returns), native clustering enabled,
   `dnsweaver` owning only Docker-derived records.
3. **Clients:** DHCP hands out both resolvers; Tailscale split DNS points at the
   Technitium pair instead of the Pi-holes once the pair answers. OPNsense taking over
   DHCP (with dnsmasq lease registration) is the target from map #6, not a verified
   deployment: the current DHCP owner stays unchanged until that migration is done.
4. **Legacy:** keep the Pi-hole containers stopped but present until the new pair has
   served for an agreed period, then remove them.

Do not add Kubernetes just to get DNS redundancy: two Technitium instances already
cover resolver failure, and a second physical host covers the hypervisor.

## Deletion safety and record ownership

What the upstream documentation states for `dnsweaver`:

- It reads hostnames from container labels (Traefik, Caddy, nginx-proxy, native
  `dnsweaver.*`, Kubernetes, Proxmox VE, Incus) and creates, updates and deletes the
  matching records.
- When the source container stops, its DNS record is cleaned up.
- Separate instance IDs and non-conflicting record scopes isolate several processes;
  this is not leader election or active-active HA.
- Provider credentials can be read from a file (`*_TOKEN_FILE`, e.g. a mounted secret).

Operational safeguards (proposed, not upstream features; each must be tested in the
pilot before relying on it):

- Confirm in a test whether a stopped `dnsweaver` prunes records or leaves them; do
  not assume either behavior.
- Run with a zone snapshot and diff the proposed changes before enabling writes.
- Reserve static, human-owned records (gateway, management, PBS, router) outside the
  automation's ownership scope.
- Never allow wildcard or zone-wide deletes; check the log for every deletion.
- Use one scoped token per instance and keep the admin token out of the automation.

## API permissions and secrets

- One API token per automation source, scoped to the zone it writes, never the
  Technitium admin token.
- Tokens live in an `.env` outside Git, with the file mode restricted; the repository
  keeps only a template.
- Rotate on removal of the source, and record which token owns which records.
- The resolver must not be exposed to the internet; the API stays on the LAN and,
  if needed remotely, behind Tailscale.

## Split DNS

- Tailscale split DNS keeps internal names resolving on the tailnet. Point it at the
  Technitium pair only after both answer.
- Once OPNsense owns DHCP (target, not verified), it registers leases and the
  resolver serves the corresponding forward and reverse records. Until then the
  current DHCP owner is unchanged.
- Search domains and the `ts.net` names stay separate from the internal zone to avoid
  shadowing.

## Failure behavior

| Failure | Effect | Mitigation |
|---|---|---|
| `dnsweaver` stops | New records missing; whether existing records persist is NOT VERIFIED | Test in the pilot; keep a zone snapshot |
| Technitium primary down | Secondary serves replicated zones | Native clustering; test failover |
| Proxmox host down | Both resolvers on it are gone | Second instance on a second physical host |
| Wrong record deleted | Name fails or resolves wrongly | Zone snapshot and diff, reserved static records, scoped token, restore from the snapshot |
| Token leaked | Zone writes by the attacker | Scoped token, rotation, LAN-only API |

## Migration and rollback outline

Migration is a separate approved unit, not this ticket.

1. Export the Pi-hole configuration and record the current resolver addresses.
2. Stand up Technitium next to Pi-hole, not replacing it.
3. Mirror the static records, snapshot the zone, run `dnsweaver` with writes disabled if its version supports it, diff the proposed changes against the snapshot, then enable writes.
4. Move one client (the Docker host) to Technitium and observe.
5. Move DHCP and Tailscale split DNS.
6. Keep Pi-hole configured and stopped for the agreed period.

Rollback: point `daemon.json`, DHCP and Tailscale split DNS back to the Pi-hole addresses, start the Pi-hole containers, and verify resolution. No zone is deleted before the rollback window closes.

## What this does not establish

- No Technitium instance was installed, and no `dnsweaver` run was executed.
- The second physical host is not available, so host-level redundancy is `NOT VERIFIED`.
- Pi-hole synchronization state and AdGuard configuration were not inspected (UIs unreachable).
- Licenses and maintenance status were read from the upstream project pages on the date of this document and must be rechecked at a pinned version before adoption.
