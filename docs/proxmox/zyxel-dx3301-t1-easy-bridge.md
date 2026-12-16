# Zyxel DX3301-T1 "Easy Bridge" - what enabling it actually changes

Status: research only (ticket #14) - no router change made.
Source: research workflow run `574c3487`, 2026-12-08; sources at the bottom.

Anything not documented is marked **[inferred]** or **[undocumented]**.

## Summary of verified behaviour

- "Bridge" on this device is **a per-WAN-interface setting**, not a global appliance mode: `Network Setting > Broadband > Modify > Mode: Routing/Bridge` (Exeltel KB, Zyxel manual). The exact label **"Easy Bridge" is not in the public DX3301 series manual [undocumented]**; it is most plausibly the Enel-firmware wording for that same bridge mode. This cannot be confirmed from a Zyxel document.
- The manual states: in Bridge mode the ISP-assigned IP address(es) are passed to devices on the LAN ports, and "you cannot use routing functions, such as QoS, Firewall, DHCP server and NAT on traffic from the selected LAN ports".
- A bridged WAN keeps only VLAN (and for DSL/ATM, QoS) settings; IP configuration (DHCP/PPPoE) is no longer terminated by the Zyxel.
- **Reboot is required** after switching a WAN to Bridge (manual, Troubleshooting).
- IPv6 is **not available on the Zyxel itself** on a connection using the bridging service (manual, Broadband table).
- The public manual covers the DX3301-T0 series; the T1 is the Enel-customised unit. Several details below are therefore inferred from the series manual and from other Zyxel bridge implementations, not from an Enel-specific document.

## Per-question answers

### 1. Does the Zyxel stop routing/NAT, and is a management address still reachable from the LAN side?

- **Routing/NAT: stops for that WAN.** Documented in the manual's Bridge Mode description. No NAT, firewall or QoS on the bridged traffic.
- **Management: yes, the LAN IP survives.** Default `<modem-default-ip>`. AAISP documents that in DX3301 bridge mode the device "will be sitting on `<modem-default-ip>`" and you reach it from a device on that subnet (try HTTPS if HTTP fails). The admin UI itself stays available.
- **Caveat:** the LAN DHCP server is often disabled once bridged. AAISP explicitly says "DHCP server is disabled" for the DX3301 in bridge mode, while Zyxel's generic bridge KB says DHCP *can* still be used. Give your laptop a static address such as `<client-static-ip>/24` before testing. From OPNsense you can reach the modem by adding a WAN VIP (e.g. `<client-static-ip>/24`) on the physical WAN interface (OPNsense forum tutorial).

### 2. Is the WAN address handed to one LAN port/device (MAC-bound) or bridged across all LAN ports?

- **Across the LAN switch, not a single MAC-bound port.** The bridge WAN config has no LAN-port selector (manual, Bridge Mode field table). The manual says "devices connected to the LAN port" (plural) and the APAS feature says "You can connect the LAN device to any LAN port".
- APAS (`Home Networking > APAS`) can pin a bridge WAN to specific LAN-device MAC addresses, which is an optional filter, not the default.
- Practical recommendation from Zyxel and AAISP: connect your router to **LAN1** (AAISP says LAN1-3, never the WAN port).
- **ISP-side MAC binding is [undocumented].** DHCP WAN does not normally bind to the CPE MAC, but some ISPs do. Only a real test tells you: if OPNsense does not get a lease after bridging, this is the first thing to suspect.

### 3. Do Wi-Fi, VoIP/telephony, DHCP server, firewall and the admin UI survive?

| Function | Status |
|---|---|
| Admin UI | **Survives** (AAISP: accessible on `<modem-default-ip>`) |
| Firewall / NAT / QoS on bridged traffic | **Not used** (manual) |
| DHCP server | **Contradictory sources:** AAISP says disabled; Zyxel generic KB says it may remain. Check it in the UI after enabling. |
| Wi-Fi | Radios may stay up, but Wi-Fi clients are on the routed LAN and lose internet once the only WAN is bridged. AAISP lists Wi-Fi as unusable in bridge mode. |
| VoIP / phone (FXS ports) | The Zyxel's SIP client needs a routed WAN. Bridging the only WAN will almost certainly break the phone service (AAISP: phone unusable). This is the biggest consequence to decide on before enabling. |

The Wi-Fi/VoIP rows are **inferred** from how the device is built plus AAISP's DX3301 notes; they are not stated for the T1/Easy Bridge in any Enel document. Verify in the UI.

### 4. CGNAT and IPv6

- **CGNAT is not removed by bridging.** The Zyxel passes through whatever address the ISP gives it. If the current WAN address is in `100.64.0.0/10`, OPNsense will receive the same shared address. Bridging removes one NAT layer (double NAT), not the carrier NAT. Record the current WAN IP first.
- **IPv6:** the Zyxel cannot run IPv6 on the bridged connection (manual). Any IPv6 or prefix delegation must be done by OPNsense (`DHCPv6-PD` / SLAAC on its WAN). Whether Enel/Open Fiber delegates a prefix through a bridge is **[undocumented]** and must be tested. If the line has no IPv6 today, bridging will not create it.
- **VLAN matters:** Enel documents the FTTH WAN as IPoE + DHCP with **VLAN ID 100 or 835 depending on provider (Fastweb or Open Fiber), CoS 0** (Enel "modem libero" page). Record the VLAN currently configured on the Zyxel WAN; OPNsense must tag the same VLAN (or you keep the VLAN on the bridge WAN). Without it, DHCP silently fails after bridging.

## UI checklist

### Before enabling

1. Log in at `<modem-default-ip>`; record model, firmware version and admin password (rear label).
2. `Network Setting > Broadband`: for every WAN entry record name, Type, Mode, Encapsulation, IPv4/IPv6 mode, **VLAN on/off, 802.1p, 802.1q**, MTU, DHCP settings.
3. `Connection Status`: record WAN IP, gateway, DNS and WAN MAC. Note whether the IP is `100.64.x.x` (CGNAT) or public.
4. `Network Setting > Home Networking`: record LAN IP/subnet, DHCP range and static leases.
5. If the phone is used: record the VoIP/SIP configuration now, or accept losing it.
6. `Maintenance > Backup/Restore`: download the configuration file.

### After enabling

1. Apply Easy Bridge (or `Broadband > Modify > Mode: Bridge`), then **reboot**.
2. Connect OPNsense to **LAN1**.
3. Set a laptop to `<client-static-ip>/24`, open `http://<modem-default-ip>` (HTTPS if needed) and confirm the UI still responds.
4. Check whether the Zyxel DHCP server is still active on the LAN; if yes, disable it to avoid two DHCP servers.
5. On OPNsense: WAN = DHCP (plus the VLAN if required), then verify lease, gateway, DNS, and whether the address is the expected CGNAT/public one.
6. Check Wi-Fi SSIDs and whether the phone still registers; note what was lost.

## Rollback

1. Keep OPNsense unplugged during rollback to avoid a second DHCP server.
2. Plug into a LAN port with a static `<modem-subnet>.x` address, open `<modem-default-ip>`.
3. Set the WAN Mode back to **Routing**, Apply, reboot; or `Maintenance > Restore` the backup taken above.
4. If the UI is unreachable: factory reset (hold the reset pin ~10 s) and reconfigure, then restore the backup.

## Sources

1. Zyxel DX3301-T0 series User's Guide (PDF), 5.3 Wired Network Setup, 7.1.2 WAN overview, 7.3 Broadband, Bridge Mode tables, Ch. 43 Troubleshooting: https://download.zyxel.com/DX3301-T0/user_guide/DX3301-T0_5.17-5.70%20Ed22.pdf
2. Zyxel KB, "Configuring Your Router in Bridge Mode / IP Passthrough Mode": https://mysupport.zyxel.com/hc/en-us/articles/7254914487186-Zyxel-Router-Configuring-Your-Router-in-Bridge-Mode-IP-Passthrough-Mode
3. AAISP, "ZyXEL DX3301" (bridge mode notes, DHCP/Wi-Fi/phone disabled, default management address): https://support.aa.net.uk/DX3301
4. AAISP, "Zyxel Bridge/Modem Mode" (LAN1-3, static address, HTTPS): https://support.aa.net.uk/Zyxel_Bridge/Modem_Mode
5. Exeltel KB, "Zyxel DX3301: use your own router (bridge mode)": https://exeltel.co.uk/knowledge-base/zyxel-router-bridge-mode/
6. Enel Energia, "Configurazione modem libero" (FTTH: VLAN 100/835, DHCP, IPoE, CoS 0): https://www.enel.it/it-it/assistenza/fibra/configurazione-modem-libero
7. Enel Energia, "Configura il tuo Modem Fibra" (DX3301-T1 hardware, ONT to WAN port): https://www.enel.it/it-it/assistenza/fibra/configurazione-modem
8. OPNsense forum, "Bridge Modem access - using VIPs": https://forum.opnsense.org/index.php?topic=36936.0
9. Zyxel LTE KB, bridge mode with only LAN1 management access (example of model-dependent behaviour): https://mysupport.zyxel.com/hc/en-us/articles/360001658193
