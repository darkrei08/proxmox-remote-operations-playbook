# DNS secondary resolver: probe evidence (OPS-24)

Ticket: GitHub issue #81 (OPS-24). Status: evidence and options only.
**No DNS configuration was changed by this ticket.** All probes were
read-only (`dig`, `ss`, and `docker inspect` reads) on 2026-12-11; no
host, DNS or Docker configuration was edited, and no service was started,
stopped or restarted.

This doc supersedes two older claims: [dns-architecture.md](dns-architecture.md)
(2026-12-10) still describes `pihole2` as an existing instance, and
[guest-inventory.md](guest-inventory.md) leaves the secondary `NOT VERIFIED`.
The 2026-12-11 probe below resolves both: `pihole2` is absent and the
secondary address has no owner. Private addresses and hostnames stay
placeholders, as in the rest of this directory.

## 1. Resolver ownership (UDP and TCP `dig` per server)

Probe: `dig @<server> A example.com`, UDP first, then TCP (`+tcp`), from
the Docker host guest.

| Server | Configured as | UDP/53 | TCP/53 | Verdict |
|---|---|---|---|---|
| `<router>` | Host `resolv.conf` nameserver | PASS, answer returned | PASS (`+tcp`), answer returned | Answering resolver |
| `<pihole1>` | LXC guest, native `pihole-FTL`, no Docker | PASS, answer returned | PASS (`+tcp`), answer returned | Answering resolver (the `<dns-primary>` role) |
| `<dns-secondary>` | Second entry in the Docker daemon `dns` list | FAIL, `dig` rc=9, no servers reached (timeout) | FAIL, TCP/53 connect fails | Dead address, no owner |
| `<docker-host>` guest itself | Not a resolver | No `:53` listener (`ss`) | No `:8053` (DoH) listener (`ss`) | Not a resolver; DoH route has no listener anywhere on this guest |

## 2. Root cause

- The Docker daemon `dns` list on `<docker-host>` (the LXC guest running
  the app stack, 16 running containers) is exactly
  `[<dns-primary>, <dns-secondary>]` (`docker inspect` / daemon config read).
- `<dns-secondary>` was the former `pihole2` address, but **no guest
  currently owns that address**: the guest inventory shows only
  `<pihole1>`; `pihole2` is absent. The secondary is a dead address, not a
  stopped service — there is nothing to start at that address.
- AdGuard UIs unreachable: no AdGuard container is running.
  `adguardhome-sync` and `adguard_exporter` exist only in `Created` state,
  and an `adghome` Compose file exists unused. Traefik itself runs (Docker
  container on `<docker-host>`, `:443` listening), so a dead UI means a
  dead backend, not a Traefik failure.
- Dead DoH route: no listener on `:8053` anywhere on the Docker host
  (`ss`), matching the first table row for `<docker-host>`.
- Sync: `adguardhome-sync` is dormant (`Created`) and `pihole2` is absent,
  so no Pi-hole sync is running. The `<traefik>` LXC guest is also stopped
  (separate legacy; unrelated to the Traefik container above).

Consequence: name resolution on the Docker host — and for containers using
the daemon `dns` list — has exactly one working server. If `<pihole1>`
fails, pulls and service discovery fail with it.

## 3. Smallest-fix options (proposed only, each a separate approval gate)

None of these is executed by this ticket. Each needs its own explicit
approval before any change.

| Option | Change | Effect | Disruption | Rollback |
|---|---|---|---|---|
| A. Remove the dead secondary (recommended, now) | Drop `<dns-secondary>` from the `daemon.json` `dns` list, restart Docker | Daemon list becomes `[<dns-primary>]`; no fake failover pretence. Primary unchanged | Brief container restart while Docker restarts | Restore the prior `daemon.json` and restart Docker |
| B. Point secondary at `<router>` | Replace `<dns-secondary>` with `<router>` in the `daemon.json` `dns` list, restart Docker | Second answering server today | Brief container restart while Docker restarts | Restore the prior `daemon.json` and restart Docker |
| C. Recreate `pihole2` at the secondary address | Create a new Pi-hole guest owning `<dns-secondary>`, configure sync from `<pihole1>` | Restores filtered redundancy on the same host | New guest build; sync still needs verification before it can be trusted | Stop/remove the new guest; daemon list then needs option A |

Trade-offs: B works today but makes an unfiltered upstream resolver the
fallback for filtered clients (privacy and latency trade-off). C restores
filtered redundancy but on the same physical host, and its sync path is
unverified (section 2). Recommendation: **A now, then the Technitium pilot
(section 4)** — remove the dead entry so the configuration stops claiming a
failover that does not exist, and spend the next step on the target
platform instead of rebuilding the interim one.

**Executed 2026-12-11: option A.** See section 6.

## 4. Isolated Technitium pilot plan (prepare only, do not deploy)

Prepared here; nothing is deployed by this ticket.

1. Reuse the existing **stopped** `<technitiumdns>` LXC guest, still on
   DHCP. Do **not** give it the `<dns-secondary>` address yet.
2. Stand it up next to `<pihole1>` without replacing it: `<pihole1>` stays
   the primary for every client during the pilot.
3. Point **one** client at the pilot guest — the Docker host — and observe
   before any wider move.
4. Acceptance checks, all must pass before any wider move:
   - UDP/53 and TCP/53 both answer (`dig`, as in section 1).
   - A zone/config export from Pi-hole is recorded (outside Git) and the
     pilot's zones match it; diff shown, not assumed.
   - Failover test: with the pilot as the Docker host's resolver, stop the
     pilot and confirm the client falls back to `<pihole1>` and recovers.
5. Rollback: point the Docker host back at `<pihole1>` (its `resolv.conf`
   / daemon list pre-pilot value) and stop the pilot guest. No other
   client was moved, so nothing else needs reverting.
6. Explicit gate: assigning the `<dns-secondary>` address to the pilot, or
   moving DHCP or Tailscale split DNS to it, is a separate approved unit —
   not part of the pilot stand-up.

## 5. What this does not establish

- No fix in section 3 was applied; the dead secondary is still configured.
- No Technitium instance was started or installed (section 4 is a plan).
- Pi-hole sync between `<pihole1>` and a future secondary remains
  `NOT VERIFIED` until a working pair exists to observe.

## 6. Execution record (2026-12-11, option A executed)

Executed 2026-12-11 (operator-approved). This section supersedes the
"no fix applied" bullets in section 5 above, which remain as the
pre-execution record.

- On `<docker-host>`, the dead secondary (`<dns-secondary>`) was removed
  from the Docker daemon `daemon.json` `dns` list; the list is now
  `[<dns-primary>]`. A backup copy of the prior `daemon.json` was kept on
  the guest, dated 2026-12-11.
- Docker was restarted cleanly (rc=0).
- All 16 previously-running containers returned (restart policies
  `always` / `unless-stopped`).
- Name resolution from the Docker host was verified working after the
  restart.

Rollback: restore the backup `daemon.json` + restart Docker.
