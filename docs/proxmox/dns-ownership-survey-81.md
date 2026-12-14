# DNS secondary resolver survey (OPS-24, #81): read-only re-probe

Status: read-only survey from this host. **No DNS, firewall or resolver
configuration was changed and nothing was deployed.** Companions:
[dns-architecture.md](dns-architecture.md) (documented state, 2026-12-10),
[dns-secondary-resolver-evidence.md](dns-secondary-resolver-evidence.md)
(<docker-host> probe and executed fix, 2026-12-11),
[gate3-readonly-inventory.md](gate3-readonly-inventory.md) (OPS-24 section).

Evidence labels, used in every row below:

- **measured-live**: probed in this run from this host; command, exit code
  and UTC timestamp are recorded in the command log of this survey.
- **documented**: taken from the repository documents cited per row; not
  re-probed here.
- **NOT VERIFIED**: unreachable from this host or not inspected; never
  inferred.

Private addresses are placeholders (`<dns-primary>`, `<dns-secondary>`,
`<router>`, `<docker-host>`), as in the rest of this directory. The probe
host for this run is a LAN guest whose own `/etc/resolv.conf` is managed by
Tailscale (`nameserver <tailnet-resolver>`, IPv6 tailnet resolver); it is not
the `<docker-host>` guest and not the Proxmox host, so guest-internal
checks (local `ss`, `docker inspect`) from the earlier probes cannot be
repeated here. Those keep their documented labels.

## 1. Resolver ownership table

Probes: `dig @<server> A example.com` (UDP, then `+tcp`, `+time=2 +tries=1`)
and the rerunnable `scripts/proxmox/dns-resolver-probe.py` (stdlib UDP and
TCP queries plus HTTPS HEAD), both at 2026-12-11T15:22Z.

| Server | Interface / port tested | UDP/53 | TCP/53 | Admin interface | Owner (label) |
|---|---|---|---|---|---|
| `<router>` (LAN gateway) | LAN, 53 + HTTPS 443 | **PASS** `dig` rc=0, NOERROR, 2 answers; probe PASS rcode=0 answers=2 (measured-live, 2026-12-11T15:22:54Z) | **PASS** `dig +tcp` rc=0, NOERROR; probe PASS (measured-live) | HTTPS/443 connection refused, FAIL (measured-live); HTTP/80 not probed this run | Answering resolver on the LAN (measured-live). Whether it is the DHCP owner is documented only as candidate by elimination: NOT VERIFIED (documented, gate3) |
| `<dns-primary>` / Pi-hole (`pihole-FTL`) | LAN guest, 53 | **NOT VERIFIED from this host**: no documented address was probed live (see section 2 note) | NOT VERIFIED from this host | NOT VERIFIED from this host | Sole answering resolver for `<docker-host>` clients (documented, dns-secondary-resolver-evidence section 1: UDP+TCP PASS there, 2026-12-11; gate3 identical) |
| `<dns-secondary>` (former `pihole2` address) | Configured only in `<docker-host>` Docker daemon `dns` list | **NOT VERIFIED from this host**: no owner address exists to probe (documented root cause, section 2) | NOT VERIFIED from this host | n/a | Dead address, no owner (documented, evidence section 1+2) |
| This probe host itself | localhost, 53 / 8053 | No `:53` listener and no `:8053` listener in `ss -lntu` (measured-live, 2026-12-11T15:22Z) | same | HTTPS 443 listener is Tailscale-served on the tailnet address only, FAIL/not-applicable on LAN (measured-live) | Not a LAN resolver (measured-live) |
| LAN neighbour candidates (4 addresses seen in `ip neigh`, names redacted) | LAN, 53 | FAIL `dig` rc=9, no servers reached (measured-live, 2026-12-11T15:22:10Z) | FAIL `dig +tcp` rc=9, connection refused (measured-live) | HTTPS 443 FAIL connection refused; 8053 FAIL connection refused (measured-live, probe 15:22:54Z) | Hosts alive at L2 (neighbour entries present) with no DNS service: not resolvers (measured-live) |

Dead DoH route, by name/role (documented, confirmed live where reachable):

- Route name `doh-cluster` -> `doh-server` compose project on
  `<docker-host>`, port 8053 (documented, service-dependency-graph and
  gate3). No listener on 8053 on `<docker-host>` (documented, evidence
  section 1) and none on this probe host (measured-live). The route is
  dead because its backend container is stopped/absent, not because the
  Traefik router is down (documented, gate3 OPS-24 row "DoH route").

Inactive sync container, by name/role (documented only):

- `adguardhome-sync` on `<docker-host>`: exists in Docker `Created` state,
  never run, so no AdGuard synchronization runs anywhere (documented,
  evidence section 2; gate3 "Sync state"; docker-inventory). Role: the
  intended AdGuard config sync; currently dormant.
- Pi-hole sync: none running. `pihole2` is absent (documented, evidence
  section 2) and no gravity-sync/sync cron entry exists on the primary
  (documented, gate3). Sync legitimacy therefore remains NOT VERIFIED
  until a working pair exists.
- Traefik routers `adguard1`, `adguard2`, `pihole1`, `pihole1-ts`,
  `pihole2` are present and enabled (documented, gate3); `adguard1/2`
  backends have no running AdGuard process/container, so their UIs are
  unreachable (TCP/443 closed from `<docker-host>`, documented). No
  AdGuard address was probed live from this host: NOT VERIFIED here.

## 2. Root cause for the unreachable secondary

Verdict (documented, corroborated live): `<dns-secondary>` is a **dead
address with no owner**, not a stopped service. Evidence, in order:

1. The `<docker-host>` Docker daemon `dns` list was exactly
   `[<dns-primary>, <dns-secondary>]` (documented, evidence section 2).
2. No guest owns the secondary address: the guest inventory shows only
   `<dns-primary>`; `pihole2`, its former owner, is absent (documented,
   evidence section 2). There is nothing to start at that address.
3. From the hypervisor: UDP times out, TCP reports host unreachable, and
   the neighbour entry is FAILED (documented, gate3 root-cause paragraph).
   From `<docker-host>`: `dig` UDP rc=9 timeout, TCP/53 connect fails
   (documented, evidence section 1).
4. Live this run: every LAN neighbour candidate except `<router>` gives
   `dig` rc=9 (UDP timeout / TCP connection refused) and refuses HTTPS
   443 and 8053, while `<router>` answers UDP and TCP with rc=0
   (measured-live, 2026-12-11T15:22:10Z and 15:22:54Z). No second
   answering resolver exists on the probed LAN segment.

Evidence level per resolver:

| Resolver | Live verdict (this run) | Documented verdict | Overall |
|---|---|---|---|
| `<router>` | Answering UDP+TCP (measured-live) | Answering, host `resolv.conf` nameserver (evidence) | **Answering** |
| `<dns-primary>` (Pi-hole) | NOT VERIFIED from this host (address is a placeholder; guest-internal probe not repeatable here) | Answering UDP+TCP from `<docker-host>` and hypervisor (evidence sections 1-2, gate3) | Answering (documented) |
| `<dns-secondary>` | NOT VERIFIED from this host (no owner address to probe) | Dead address, no owner (evidence sections 1-2; gate3 neighbour FAILED) | **Dead, no owner** |
| AdGuard UIs (`adguard1/2`) | NOT VERIFIED from this host | TCP/443 closed, no running AdGuard (evidence, gate3) | Unreachable backends (documented) |
| DoH (`doh-cluster`:8053) | No listener on 8053 on this host (measured-live) | No listener on `<docker-host>`, backend stopped (evidence, gate3) | **Dead route** (documented + live-local) |

Executed since the earlier probe: option A (remove the dead secondary
from `daemon.json`) was executed 2026-12-11 on `<docker-host>` with
operator approval; see evidence section 6. This survey changes nothing.

## 3. Smallest secondary-resolver fix: SEPARATE APPROVAL GATE

**Approval gate G-81-A. Not applied by this ticket.** The earlier
execution of option A removed the dead entry; what remains is to restore
a *working* secondary without touching the working primary.

Proposed smallest fix (option B from evidence section 3, restated as a
gate):

1. On `<docker-host>` only, replace/set the Docker daemon `dns` list to
   `[<dns-primary>, <router>]` in `daemon.json`, keeping a dated backup.
2. Restart Docker; confirm all previously running containers return.
3. Verify from `<docker-host>`: `dig @<dns-primary>` and `dig @<router>`,
   UDP and TCP each, all answer (commands in section 5).

Why this is smallest: `<router>` is the only other measured-live
answering resolver on the LAN (section 1). Trade-off, stated explicitly:
containers would fall back to an unfiltered upstream resolver, so
filtered-block behaviour changes on failover. Rollback: restore the
backup `daemon.json` and restart Docker (primary unchanged throughout).

Gate rule: no step in this section runs until a maintainer approves it
in writing against this document. Recreating `pihole2` (evidence option
C) and any Technitium address assignment stay separate gates.

## 4. Isolated Technitium pilot plan (prepare only, no deploy)

**Approval gate G-81-B. Nothing is deployed by this ticket.**

1. Reuse the existing **stopped** Technitium-named LXC guest (1 core,
   512 MiB as configured, DHCP-addressed; documented, gate3). Do not
   assign it the `<dns-secondary>` address.
2. Start it beside `<dns-primary>`; the primary keeps serving every
   client. Stand-up itself needs its own approval (starting a guest is
   a state change, outside this read-only ticket).
3. Point exactly one client, `<docker-host>`, at the pilot guest.
4. Acceptance, all required before any wider move: UDP+TCP dig PASS
   (section 5 commands); zone/config export from Pi-hole recorded
   outside Git and diffed against the pilot zones; failover test with
   the pilot stopped confirms fallback to `<dns-primary>` and recovery.
5. Rollback: point `<docker-host>` back at `<dns-primary>` and stop the
   pilot guest. No other client moved.
6. Separate later gates: assigning `<dns-secondary>` to the pilot,
   moving DHCP or Tailscale split DNS, cluster membership.

## 5. Rerunnable probe and verification commands

```text
scripts/proxmox/dns-resolver-probe.py --timeout 3 \
  --label router=<router> <dns-primary> \
  --http <router>:443
sh tests/dns-probe/run.sh
dig @<server> A example.com +time=2 +tries=1            # UDP
dig @<server> A example.com +tcp +time=2 +tries=1       # TCP
bash scripts/checks/privacy-scan.sh docs/proxmox/dns-ownership-survey-81.md scripts/proxmox/dns-resolver-probe.py
```

Probe contract: exit 0 only if every UDP and TCP DNS probe answers;
exit 1 if any fails; exit 2 on usage errors or no servers. `dig` rc=9
means no servers could be reached. With no arguments the probe uses the
IPv4 and IPv6 nameservers from `/etc/resolv.conf`.

Live command log for this run (this host, UTC):

1. 2026-12-11T15:22:10Z `dig` UDP/TCP per LAN neighbour candidate:
   `<router>` rc=0 both transports (NOERROR, answers returned); the
   other four candidates rc=9 both transports.
2. 2026-12-11T15:22:49Z `dig @<router>` UDP rc=0, TCP rc=0;
   `dig @<one-candidate>` UDP rc=9 "connection refused / no servers
   could be reached", TCP rc=9 connection refused.
3. 2026-12-11T15:22:54Z `dns-resolver-probe.py` (labelled targets above):
   router UDP PASS rcode=0 answers=2, TCP PASS; all other candidates
   UDP FAIL timeout, TCP FAIL ConnectionRefusedError 111; HTTPS HEAD
   443 and 8053 FAIL connection refused; probe exit code 1.
4. `sh tests/dns-probe/run.sh` exit 0 (6 passed, 0 failed): local
   UDP/TCP responder PASS, closed port exit 1, bad label exit 2.
5. `ss -lntu` on this host: no `:53` and no `:8053` listener
   (measured-live).

## 6. What this survey does not establish

- `<dns-primary>` and `<dns-secondary>` live state from this host:
  placeholders only, NOT VERIFIED here; their verdicts rest on the
  documented `<docker-host>`/hypervisor probes cited per row.
- DHCP ownership, Pi-hole sync legitimacy, AdGuard configuration: NOT
  VERIFIED (documented status unchanged).
- No Technitium instance was started; section 4 is a plan behind gate
  G-81-B.
