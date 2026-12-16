# IPv6 handling for the OPNsense migration

Line: FTTH on Open Fiber GPON, Zyxel DX3301-T1 bridged, WAN DHCP behind CGNAT.
Plan: OPNsense (Proxmox VM) as router, 6 VLANs, OPNsense owns DHCP, Pi-hole LXC stays LAN DNS.

## 1. Does this line delegate an IPv6 prefix?

Short answer: unknown from the recorded facts, and it depends on the ISP, not on
Open Fiber alone. Open Fiber runs the access network; IPv6 availability and the
delegated prefix size are configured per operator. Open Fiber reported an IPv6
field rollout starting in 2024, but that does not mean every wholesale customer
receives a prefix.

The Zyxel cannot answer the question: on a bridged WAN it does not run IPv6
(the DX3301 manual states IPv6/MLD are unavailable on a bridged WAN). The
request must be made by OPNsense.

Read-only tests (run on the OPNsense console or a laptop plugged behind the
bridged WAN, never on the Proxmox host):

1. Before configuring anything, open `Interfaces -> Overview`. WAN shows only a
   `fe80::` address if nothing is delegated; a global address plus a
   "IPv6 Prefix Delegation" entry means the ISP already answers DHCPv6.
2. Passive capture, no packets sent:
   `tcpdump -ni <wan-if> -vv 'ip6 and (icmp6 or udp port 546 or udp port 547)'`
   Look for ICMPv6 Router Advertisement (type 134) with a Prefix Information
   Option, and DHCPv6 Advertise/Reply from the ISP.
3. One Router Solicitation with `rdisc6 <wan-if>` (package `ndisc6`) prints the
   RA, its prefix and flags. It sends one RS and changes no configuration.
4. With OPNsense WAN set to DHCPv6 and "Request prefix only", the log
   (`/var/log/dhcpd.log` or `dhcp6c`) shows the delegated prefix and size.

Decide from the prefix size: 6 VLANs need six /64s, so a /60 or /56 works, a
single /64 does not.

## 2. OPNsense WAN and per-VLAN assignment

WAN (`Interfaces -> [WAN]`):

- IPv6 Configuration Type: `DHCPv6` (over PPPoE if the ISP uses PPPoE, over the
  DHCP WAN interface otherwise). Enable "Request prefix only" and "Send prefix
  hint" only after the capture shows what the ISP offers.
- Keep the automatic WAN rule that allows the DHCPv6 client (UDP 546 to 547);
  do not open 547 inbound to the network.

Each VLAN (`Interfaces -> [VLAN]`):

- IPv6 Configuration Type: `Track Interface`, interface `WAN`, prefix ID 0 to 5
  (one per VLAN; 0 is the management VLAN).
- Router Advertisements (`Services -> Router Advertisements`, or dnsmasq RA):
  `Unmanaged` for SLAAC-only, `Assisted` for SLAAC plus DHCPv6 options,
  `Managed` if you want DHCPv6 addresses. The RA default router is OPNsense.
- RDNSS: Pi-hole's IPv6 address (see below). DNSSL optional.
- DHCPv6 service on the VLAN only if the RA mode is Assisted or Managed.
- Firewall: allow ICMPv6 from any to any (needed for neighbor discovery, even
  on the WAN), and allow DNS to Pi-hole and the return path.

If the ISP delegates only one /64, do not use NAT66 to paper over it: give IPv6
to the management VLAN or leave IPv6 off and keep the rest IPv4-only.

## 3. Pi-hole as IPv6 DNS

- Pi-hole serves A and AAAA queries over IPv6 like over IPv4; there is no
  separate "IPv6 client" mode. It only needs an IPv6 address on its VLAN and
  port 53 reachable from the client VLANs.
- Use a stable ULA for it (e.g. `fd00:...::53`) and a matching AAAA in Pi-hole
  local DNS. Global addresses change when the ISP re-delegates the prefix;
  a DNS server advertised via RDNSS must not move.
- Point RDNSS at Pi-hole, not at OPNsense. RDNSS advertises DNS servers,
  while the RA default route stays OPNsense. Advertising OPNsense would make
  clients bypass Pi-hole.
- Do not enable Pi-hole's own SLAAC/RA server (`dhcp.ipv6`) while OPNsense does
  RA: two RAs on one link create duplicate routes and DNS.
- Pi-hole needs an IPv6 upstream (OPNsense on a ULA/link-local address, or a
  public resolver); otherwise IPv6 clients get answers only for A records and
  AAAA lookups fail.

## 4. Recommendation

**Test now, enable later, only if the ISP delegates /60 or larger.**

Why: the CGNAT WAN makes IPv6 genuinely valuable, but the migration's priority
is a stable IPv4 router and VLAN plan. A half-working IPv6 (one /64 for six
VLANs, or a broken upstream) produces slow browsing and harder support cases
than no IPv6. Run the read-only tests above during the cutover, record the
prefix size, and turn IPv6 on per VLAN afterwards.

Rollback (minutes, no reboot):

1. Set each VLAN IPv6 to `None` and WAN IPv6 to `None`.
2. Disable RA and DHCPv6 on the VLANs.
3. Clients drop the AAAA/prefix when the RA lifetime expires; Pi-hole keeps
   serving over IPv4 in the meantime.
4. Remove the Pi-hole RDNSS entry last.

## Not verified

- Whether this specific ISP delegates a prefix, and its size; nothing on the
  recorded facts shows it was tested.
- The exact WAN encapsulation (IPoE vs PPPoE) and VLAN ID for this line.
- The DX3301-T1 firmware menu names; the manual consulted is the DX3301-T0.
- That Pi-hole in the current LXC has IPv6 enabled and a ULA address.
- No command in this document was run against the live OPNsense VM or the
  Proxmox host.

## Sources

- Open Fiber support (IPv6 issues go to the ISP): https://openfiber.it/supporto/
- Open Fiber 2024 Sustainability Report (IPv6 project): https://openfiber.it/app/uploads/2025/05/2024-Sustainability-Report.pdf
- Zyxel DX3301 user guide (bridged WAN and IPv6): https://download.zyxel.com/DX3301-T0/user_guide/DX3301-T0-UG.pdf
- OPNsense IPv6 manual: https://docs.opnsense.org/manual/ipv6.html
- OPNsense IPv6 over DSL how-to: https://docs.opnsense.org/manual/how-tos/ipv6_dsl.html
- OPNsense Router Advertisements: https://docs.opnsense.org/manual/radvd.html
- OPNsense Dnsmasq DNS/DHCP: https://docs.opnsense.org/manual/dnsmasq.html
- Pi-hole + OPNsense guide: https://docs.pi-hole.net/routers/opnsense/
- Pi-hole FTL DHCP/RA config: https://docs.pi-hole.net/ftldns/configfile/
- Pi-hole prerequisites/ports: https://docs.pi-hole.net/main/prerequisites/
