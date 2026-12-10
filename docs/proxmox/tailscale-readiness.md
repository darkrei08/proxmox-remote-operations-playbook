# Tailscale readiness inventory (OPS-25, issue #82)

- Date: 2026-12-10 (live read-only pass)
- Scope: readiness inventory only. Nothing was installed, configured,
  joined, started, stopped or reconfigured by this pass; no tailnet was
  joined by this session. Guest exec was limited to non-protected
  guests the `ts1` role guest and the Docker host role guest over the LAN
  SSH path; the protected Herdr guest was never entered.
- Evidence: [gate3-readonly-inventory.md](gate3-readonly-inventory.md)
  (the `ts1` role guest exists; DNS findings), [dns-architecture.md](dns-architecture.md)
  (issue #47 split-DNS and Technitium target),
  [access.md](access.md) (SSH key roles only). Live probes were serial,
  bounded (`timeout 30` per call), host-level `pct status` plus
  `pct exec` presence/state checks.
- Recording boundary: roles, counts and states only. No tailnet
  addresses, device hostnames beyond the guest role names already in
  the repository docs, auth/node keys, ACL or policy contents, or
  account identifiers were read into this document. The full
  `tailscale status` output was parsed inside the `ts1` guest; only
  the aggregate fields listed below left the guest.

## Acceptance mapping (issue #82)

| #82 acceptance item | Where addressed |
|---|---|
| Current access-route inventory (roles only) | Routes by role table below |
| Candidate placement and explicit non-goals | Placement evaluation; pilot non-goals |
| Prerequisites and open decisions listed | Prerequisites section |
| No Tailscale installed or configured by this ticket | Read-only statement above; live pass made no changes |

## Routes by role (live 2026-12-10)

| Role | Path class | Auth / state observed |
|---|---|---|
| Operator/agent SSH to the PVE host | LAN-direct (this session's path) | Public-key file role per [access.md](access.md); batch/identities-only SSH. No Tailscale client on the host (binary absent, service inactive) |
| Herdr/Pi agent sessions | Local to the same host: sessions run inside the protected Herdr guest on this PVE host | No VPN observed for this path; inside state `NOT VERIFIED` by the protection boundary (never entered) |
| `ts1` guest | Existing Tailscale device, guest-local | `tailscaled` present and active/enabled; see ts1 state below. WireGuard/OpenVPN binaries absent in this guest |
| Docker host | LAN | 0 running containers with a Tailscale-matching name (`docker ps` names/count only) |
| PVE host tunnels | LAN host | `wg` binary present on the host; OpenVPN and Tailscale binaries absent. Whether any WireGuard interface is configured/active on the host: `NOT VERIFIED` (interface inventory was scoped to `ts1` only) |
| `ts1` interfaces | Guest-local | `lo`, `eth0`, `tailscale0` (names only) |

## ts1 state (counts and states only, live 2026-12-10)

Parsed in-guest from `tailscale status`; raw status was not exported
to this document or report.

| Field | Value |
|---|---|
| `tailscale` / `tailscaled` binaries | Present |
| Service state | active, enabled |
| Client version | 1.106.4 |
| BackendState | Running |
| Own-device count | 1 |
| Peer count | 19 |
| Exit node advertised by this device | yes |
| Exit node advertised by any peer/device seen | yes |
| IPv4 subnet routes advertised (count, this device) | 2 |
| IPv4 subnet routes advertised (count, all devices seen) | 2 |
| MagicDNS enabled (boolean field only) | yes |
| DERP reachability probe | One read-only DNS query for a DERP hostname from the host returned an answer (answer count 1; value not recorded). Relay reachability beyond DNS: `NOT VERIFIED` |

Reading note: this contradicts the issue premise "no Tailscale
configuration exists yet in this project" — The `ts1` guest already runs an
enrolled, Running device that advertises an exit node and subnet
routes. Who owns that enrollment, and whether those advertisements
are authorized intent or legacy state, is `NOT VERIFIED` here and is
a prerequisite below, not a finding to act on in this ticket.

## Split-DNS interaction

- `ts1` resolver config: 1 nameserver entry in `/etc/resolv.conf`
  (count only); `systemd-resolved` present and active in the guest.
- Gate 3 (live 2026-12-10, [gate3-readonly-inventory.md](gate3-readonly-inventory.md)):
  the primary Pi-hole container owns port 53 (UDP+TCP answering);
  the configured secondary does not answer; LAN DHCP owner is
  `NOT VERIFIED`.
- [dns-architecture.md](dns-architecture.md) target: Tailscale split
  DNS points at the Technitium pair only after both answer, with the
  `ts.net` names kept separate from the internal zone.
- Interaction risk, unchanged by this pass: enabling MagicDNS/split
  DNS on any pilot device before the resolver pair answers would
  shadow the working primary for tailnet clients. `ts1` currently
  reports MagicDNS enabled at the tailnet level (boolean above);
  per-device DNS behaviour for LAN names is `NOT VERIFIED`.

## Placement evaluation (analysis only, decides nothing)

| Candidate | Fits | Must not / constraints |
|---|---|---|
| PVE host itself | Always-on, LAN-central, no extra guest | Host is CPU-saturated with swap effectively full (Gate 3 live figures); a host-level tunnel change touches the management plane of every guest. Must not become the sole admin path while host load/swap are unstable; LAN SSH must remain independent |
| `ts1` guest (existing) | Already enrolled and Running; already advertises exit node + subnet routes (counts above); isolated from the host and from the protected guest | Pre-existing enrollment/traffic intent is `NOT VERIFIED` (ownership, authorization of current advertisements). Using it as-is for a pilot would inherit exit/default and subnet behaviour that phase 1 defines as non-goals. Must not replace the primary resolver (port 53 owner) |
| Orchestration guest (protected Herdr guest) | Runs the agent sessions | Protected by boundary (never entered); coupling agent infrastructure to a VPN client would blur the protection boundary. Excluded as a placement in this pass |
| ThinkCentre (second physical host) | Would give routing/DNS a failure domain separate from the PVE host, matching the dns-architecture target | Unavailable (issue #83 per task brief); cannot be evaluated live |

## Prerequisites and open decisions

1. Tailnet account ownership and OAuth/IdP provider policy: who owns
   the tailnet the existing `ts1` device is enrolled in; no account
   was created or joined here. Decision owner needed before any
   pilot enrolment.
2. Authorization review of the pre-existing `ts1` state: exit-node and
   subnet-route advertisements already present (counts above) must be
   confirmed as intended or removed under a separate approved change;
   this pass changed nothing.
3. ACL/tag design ownership: device tags, admin-path rules and who
   approves policy changes. No policy contents were read here.
4. Subnet-router decision: which LANs, if any, should ever be
   advertised, and by which device. Phase 1 pilot: none (non-goal).
5. Exit-node decision: whether any device should advertise one, and
   where. Phase 1 pilot: no exit-node default (non-goal).
6. MTU/DERP reachability: only DNS resolution for a DERP hostname was
   observed (answer count 1). Path MTU and relayed-vs-direct paths
   are `NOT VERIFIED` and belong to the pilot test plan.
7. Interaction with future OPNsense (#47) and the Technitium
   migration (#81 repair proposal in Gate 3): split DNS must point
   at resolvers that actually answer; DHCP ownership is still
   `NOT VERIFIED`, so no DNS takeover can be sequenced before those
   decisions land.
8. Key expiry and rotation policy: node-key expiry, auth-key handling
   if ephemeral enrolment is used, and revocation procedure. No keys
   were read in this pass.

## Future pilot acceptance tests (defined, not run)

1. DNS over the tailnet resolves LAN names through the existing
   primary resolver guest (port 53 owner unchanged).
2. SSH latency baseline: tailnet path to a pilot device measured
   against the LAN-direct baseline to the PVE host.
3. No split-DNS breakage: LAN clients and the Docker host still
   resolve via the primary resolver exactly as before the pilot.
4. Rollback = stop the pilot Tailscale service; verify LAN SSH and
   DNS are restored to the pre-pilot state.
5. Admin-path independence: the pilot may fail or be stopped without
   losing LAN SSH to the PVE host or access to the protected guest
   boundary.

## Pilot non-goals (explicit)

- No exit-node default in pilot phase 1.
- No subnet advertisement in pilot phase 1.
- No DNS takeover: no MagicDNS/split-DNS change that replaces or
  shadows the primary resolver before the #47/#81 resolver work
  answers on both resolvers.

## NOT VERIFIED

- Tailnet account ownership, OAuth provider, and authorization status
  of the existing `ts1` enrollment and its current advertisements.
- Inside state of the protected Herdr guest (by boundary), including
  whether any VPN client runs there; the session path is recorded as
  local/LAN with no VPN observed.
- Whether the host `wg` binary corresponds to any active tunnel.
- Relayed vs direct path quality, MTU, and latency (pilot scope).
- Per-device LAN-name resolution behaviour over the existing tailnet.
- LAN DHCP owner (carried over from Gate 3, unchanged).

## Refresh

```bash
ssh root@<proxmox-host> 'pct exec <ts1-ct> -- tailscale status --json'
```

Parse counts/states locally; never paste raw status, addresses or
keys into the repository. Placeholders are redacted per
[CONTRIBUTING.md](../../CONTRIBUTING.md).
