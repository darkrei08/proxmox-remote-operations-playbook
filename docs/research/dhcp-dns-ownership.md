# DHCP/DNS ownership after moving the router to OPNsense

Status: research only (ticket #15) - no network change made.
Source: research workflow run `8c751acf`, 2026-12-08; sources at the bottom.

## Comparison

Legend: **SPOF** = single point of failure; **Loop** = DNS loop risk; **Lease** = DHCP lease migration; **VLAN** = relay/interface handling; **v6** = RA/DNS for IPv6; **PH down** = behaviour when pi-hole dies; **Cutover** = what breaks while switching.

| Criterion | 1. OPNsense DHCP+DNS | 2. OPNsense DHCP, pi-hole DNS | 3. pi-hole DHCP+DNS | 4. Per-VLAN split |
|---|---|---|---|---|
| **SPOF** | One: the OPNsense VM (already a routing SPOF) | Two services, but DNS is a hard SPOF for the LAN | One: pi-hole is DHCP *and* DNS | Mixed: each VLAN picks its own SPOF, two places to debug |
| **Loop** | None structurally (one resolver) | Real: only if Unbound forwards back to pi-hole, or pi-hole conditional-forwards a domain Unbound forwards to pi-hole | Real: same as option 2 plus pi-hole must not use its own host resolver as upstream | Highest: per-VLAN forwarders invite A->B->A paths |
| **Lease** | Re-create reservations in Kea/dnsmasq; no documented import from the ISP router | Same, plus keep pi-hole's DNS records untouched | Move leases into pi-hole's embedded dnsmasq; reservations re-created there | Several servers to migrate, one per segment policy |
| **VLAN** | Native: one DHCP instance per VLAN interface, no relay | Native: OPNsense serves each VLAN directly | Needs OPNsense `dhcrelay` per VLAN to the LXC (relay binds port 67, so no DHCP server on OPNsense at the same time); relayed networks need an explicit netmask | Depends per VLAN; some direct, some relayed |
| **v6** | radvd/dnsmasq RA with RDNSS = OPNsense, consistent | RA on OPNsense, but RDNSS must be set **explicitly** to pi-hole or IPv6 clients bypass blocking; DHCPv6 DNS option is a second place to set it | RA stays on OPNsense (pi-hole does not do RA); DHCPv6 handling in pi-hole is limited (unverified for v6) | Per-interface RDNSS actually fits this model, but every interface needs its own correct value |
| **PH down** | No impact if pi-hole is retired; Unbound DNSBL replaces blocking | Total LAN name resolution down; DHCP and routing keep working | Total LAN DNS down *and* no new leases/renewals after expiry | Only the VLANs pointing at pi-hole are affected |
| **Cutover** | Biggest single change: blocking lists, DNS UI and habits move at once | Smallest: only the DHCP server changes, DNS is untouched and reversible | Must guarantee exactly one DHCP server per segment; relay config for every other VLAN | Many partial states; hardest to reason about mid-migration |

## Recommendation: option 2

Reasons, strongest first:

1. **Smallest reversible change.** DNS already works; only the DHCP server moves. Rollback is "re-enable DHCP on the Zyxel", not "rebuild DNS and blocking".
2. **No relay, no port 67 conflict.** OPNsense serves each VLAN interface directly (option 3 needs `dhcrelay` for every VLAN except the pi-hole's own).
3. **Use dnsmasq, not Kea, for DHCP.** OPNsense documents that Kea has no dynamic lease->DNS registration in Unbound (only static reservations, on DNS restart), while dnsmasq registers lease hostnames and is the documented default for home-sized networks. Pi-hole can then resolve local names via reverse servers ("conditional forwarding") to OPNsense.
4. **Loop is avoidable by construction.** pi-hole upstream = Unbound only; Unbound must never query-forward to pi-hole; the local domain is answered on exactly one side.
5. **IPv6 stays where the router is.** RA must come from OPNsense anyway; set RDNSS explicitly to pi-hole (radvd lets you specify up to three servers) and mirror it in the DHCPv6 DNS option. Android uses RDNSS only, so this row is not optional if IPv6 is enabled.

Switch to **option 1** later if you are willing to retire pi-hole: Unbound has native DNSBL support, and one resolver removes the forwarding hop and the conditional-forwarding dependency. Do not do both at once.

Do **not** pick option 3 for a 6-VLAN plan: pi-hole becomes the DHCP and DNS SPOF, VLANs need relaying, and a pi-hole upgrade now risks leases, not just names. Option 4 is defensible only once VLAN APs exist and per-VLAN policy (IoT/guest unfiltered or filtered differently) is a real requirement.

Notes on failure behaviour: hand out **only one** DNS address in DHCP option 6. A second DNS server is not redundancy, it is intermittent blocking plus slow timeouts. Keep OPNsense Unbound listening on each VLAN so an outage can be worked around by flipping the DHCP DNS option.

Unverified / mark before committing: whether the pi-hole LXC and the OPNsense VM share one Proxmox host (that would collapse the "independent SPOF" argument), how to export reservations from the Zyxel DX3301-T1, whether the ISP provides IPv6, and pi-hole v6's DHCPv6 support.

## Cutover sketch (option 2, one segment at a time)

1. Proxmox snapshot of the OPNsense VM; back up pi-hole (`teleporter`/`pihole.toml`); write down the Zyxel reservations.
2. Build the VLAN interfaces and firewall rules: allow VLAN -> pi-hole:53 and -> OPNsense:53, block all other DNS out.
3. Enable OPNsense **dnsmasq** DHCP on one wired VLAN only: gateway = OPNsense VLAN IP, DNS = pi-hole IP, domain = `home.arpa` or your existing domain, short lease (1 h) during the migration.
4. Enable Unbound with DHCP static registration and radvd (or dnsmasq RA) with RDNSS = pi-hole.
5. Test with one wired client before touching the Zyxel.
6. Disable DHCP for that segment on the Zyxel, enable it on OPNsense, then verify with `ip -4 addr`, `resolvectl status`, `dig @<pi-hole> host.local`, and the lease tables on both boxes.
7. Repeat per VLAN; raise lease times once stable. Roughly 20-30 minutes per segment plus renewal waits.

## Rollback sketch

1. Re-enable DHCP on the Zyxel for that segment, disable it on OPNsense. Do this within one lease time (hence the 1 h leases).
2. Keep the Zyxel's LAN IP unchanged during phase 1 so the gateway does not move twice.
3. If DNS is broken, restore the pi-hole config backup; if routing is broken, restore the Proxmox snapshot.
4. Never leave both DHCP servers enabled "just in case": that is the failure mode that produces duplicate addresses and takes an afternoon to untangle.

## Sources

- OPNsense, DHCP (dnsmasq/Kea/ISC/dhcrelay overview, Kea has no dynamic lease->DNS): https://docs.opnsense.org/manual/dhcp.html
- OPNsense, KEA DHCP (DDNS agent, static reservation registration): https://docs.opnsense.org/manual/kea.html
- OPNsense, Unbound DNS (Register ISC DHCP4 Leases, Register DHCP Static Mappings, Query Forwarding): https://docs.opnsense.org/manual/unbound.html
- OPNsense, Dnsmasq DNS & DHCP (lease registration, default DHCP/RA, "when in doubt use Dnsmasq"): https://docs.opnsense.org/manual/dnsmasq.html
- OPNsense, Router Advertisements (RDNSS/DNSSL defaults and explicit servers): https://docs.opnsense.org/manual/radvd.html
- OPNsense, DHCrelay (port 67, multiple destinations): https://docs.opnsense.org/manual/dhcrelay.html
- Pi-hole, Docker DHCP and network modes (broadcast, relay requirement): https://docs.pi-hole.net/docker/dhcp/
- Pi-hole, Post-install (router hands out pi-hole as DNS; built-in DHCP; host-upstream warning): https://docs.pi-hole.net/main/post-install/
- Pi-hole, FTL configuration reference (`[dhcp]` options, `dns.revServers` reverse/conditional forwarding): https://docs.pi-hole.net/ftldns/configfile/
- Pi-hole, Docker configuration (DHCP capabilities, `--net=host`): https://docs.pi-hole.net/docker/configuration/
