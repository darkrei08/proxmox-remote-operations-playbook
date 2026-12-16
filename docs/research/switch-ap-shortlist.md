# Switch and AP shortlist for the VLAN migration

Status: research only (ticket #13) - no purchase decision, prices as of 2026-12-08.
Source: research workflow run `daa2744f`, 2026-12-08, web sources listed at the bottom.

Balanced pick: **TP-Link SG2210XMP-M2 + UniFi U7 Lite**, ~389 EUR VAT incl. Budget floor for working VLANs: **~115 EUR**.

Prices checked **2026-12-08**. Ubiquiti Store EU prices are listed ex-VAT and incl. VAT; Geizhals/idealo prices are usually VAT incl. OPNsense on the Proxmox VM does all inter-VLAN routing; the switch only needs 802.1Q tagging, the APs only need SSID-to-VLAN mapping.

## Summary

- Any 802.1Q switch works: the switch does not need to be from the same vendor as the APs.
- The real constraint is the AP: the Nest mesh cannot map SSIDs to VLANs, so 1 VLAN-capable AP is the minimum, 2-3 for coverage.
- Free local controllers exist for both ecosystems (UniFi Network self-hosted, Omada Software Controller); no cloud subscription is required for VLANs.
- OpenWrt currently covers the cheap APs (EAP615-Wall, U6+) but not the newer Wi-Fi 7 ones (U7 Lite).

## 1. Managed switch shortlist

| Model | Price (dated) | Ports | PoE | VLAN / mgmt | Noise, power |
|---|---|---|---|---|---|
| TP-Link TL-SG108PE | ~46 EUR (Geizhals, 2026-12) | 8x 1G (4 PoE+) | 64 W | 802.1Q Easy Smart; local web UI, no cloud needed | Fanless; PoE total 64 W, own draw not verified |
| TP-Link SG2210XMP-M2 | 276 EUR (idealo.de, 2026-12) / 294 EUR (idealo.it, 2026-11) | 8x 2.5G PoE+ + 2x 10G SFP+ | 160 W | L2+ managed, 802.1Q, per-port tag/untag; Omada controller or standalone web, cloud optional | Fanless; 160 W PoE budget, own draw not verified |
| Ubiquiti USW-Flex-2.5G-8-PoE | 179 EUR ex VAT / 240.34 EUR incl (eu.store.ui.com, 2026-12-08) + 210 W AC adapter 70 EUR ex VAT / 85.40 EUR incl | 8x 2.5G PoE++ + 1x 10G RJ45/SFP+ combo | 196 W with AC adapter, 76 W when PoE+++ powered | UniFi managed, 256 VLANs; UniFi Network controller required | Fanless; 17 W excl. PoE with adapter, 210 W max incl. PoE |
| Netgear MS108EUP (alternative) | 251.95 EUR (idealo.de, 2026-12) | 8x 2.5G (4 PoE+, 4 PoE++) | 230 W | Easy Smart, 64 VLANs; local web UI, Insight optional | Fanless; 230 W worst case |

Notes:
- TL-SG108PE is the only 1G option here; it is fine for APs (each AP draws ~10-13 W and uplinks under 1G).
- USW-Flex without the AC adapter only gives 76 W on PoE+++ input: buy the adapter for 3 APs plus headroom.
- All four are silent (fanless).

## 2. VLAN-capable AP shortlist

| Model | Price (dated) | Wi-Fi | SSID/VLAN | Controller needed | OpenWrt | Power |
|---|---|---|---|---|---|---|
| TP-Link EAP615-Wall | 69 EUR (idealo.de, 2026-12) / 80.28 EUR (Geizhals.at, 2026) | Wi-Fi 6 AX1800 | Multi-SSID, VLAN per SSID (Omada or standalone) | Optional: Omada free software controller / Cloud Essentials free | Yes, official (25.12.x device table) | 802.3af/at PoE in, 13 W PoE passthrough out |
| TP-Link EAP653 | 79 EUR (Geizhals.at) / 88.77 EUR (idealo.de, 2026-12) | Wi-Fi 6 AX3000 | Multi-SSID, VLAN per SSID via Omada (documented by TP-Link) | Optional: Omada free software / Cloud Essentials free | No (Qualcomm-based) | PoE+ 802.3at |
| Ubiquiti U7 Lite | 89 EUR ex VAT / 119.56 EUR incl (eu.store.ui.com, 2026-12-08) | Wi-Fi 7, 4 streams, 2.5G uplink | 8 BSSIDs per radio, VLAN per SSID | Yes for management: UniFi Network (free self-hosted) | No official support (forum request only) | 13 W max, 802.3af |
| Ubiquiti U6 Pro | 145 EUR ex VAT / 193.98 EUR incl (eu.store.ui.com, 2026-12-08) | Wi-Fi 6, 6 streams, 1G uplink | 8 BSSIDs per radio, VLAN per SSID | Yes: UniFi Network (free self-hosted) | No official support (ipq5018) | 13 W max |

Notes:
- EAP650 is **end of life** (TP-Link product page) and is replaced here by EAP653.
- U6+ (89 EUR ex VAT, OpenWrt-supported) was sold out, restock expected 2026-12-17.
- All APs can serve 3+ SSIDs; 3 APs x 13 W = 39 W, well inside every PoE budget above.

## 3. Software / ecosystem check

| Vendor | Local controller | Cloud | OpenWrt |
|---|---|---|---|
| Ubiquiti | UniFi Network Server, free self-hosted (Docker/Proxmox); UniFi OS Server is the current form | Optional, not required; official hosting is paid but unnecessary | U6+ / U6 LR yes, U6 Pro / U7 Lite no |
| TP-Link Omada | Omada Software Controller, free; OC200 hardware optional (~80 EUR) | Omada Cloud Essentials free tier; Cloud Standard paid | EAP615-Wall yes, EAP653 no |
| Netgear | Local web UI | Insight optional, not needed for VLANs | No |
| OpenWrt APs | None needed (local LuCI) | None | n/a |

## 4. Recommendations

Switch:
- **Budget: TL-SG108PE (~46 EUR)** - VLANs now, 1G and 64 W only.
- **Balanced: SG2210XMP-M2 (~269 EUR)** - 2.5G on all ports, 160 W PoE, 10G uplinks, fanless.
- **Pro: USW-Flex-2.5G-8-PoE + 210 W adapter (~326 EUR incl)** - PoE++ on every port, 196 W, 10G uplink, UniFi-managed.

Access point:
- **Budget: EAP615-Wall (69 EUR)** - cheapest Wi-Fi 6 AP that can run OpenWrt and do SSID-per-VLAN.
- **Balanced: U7 Lite (119.56 EUR)** - Wi-Fi 7 and 2.5G uplink at 13 W, free UniFi controller.
- **Pro: U6 Pro (193.98 EUR)** - 6 streams, 250+ clients, better for a busy house.

**Minimum spend to get VLANs working end to end: ~115 EUR** (TL-SG108PE + EAP615-Wall, OpenWrt on the AP, OPNsense doing the routing, no controller). With vendor management instead: same hardware plus a free controller VM on Proxmox. A 3-AP balanced build lands at ~628 EUR VAT incl (SG2210XMP-M2 + 3x U7 Lite).

## Sources

- eu.store.ui.com: U6 Pro, U7 Lite, U6+, USW-Flex-2.5G-8-PoE (checked 2026-12-08)
- techspecs.ui.com: U6 Pro, U7 Lite, USW-Flex-2.5G-8-PoE
- geizhals.de / geizhals.at / idealo.de / idealo.it: SG2210XMP-M2, MS108EUP, EAP653, EAP615-Wall, TL-SG108PE
- tp-link.com / omadanetworks.com: EAP650 (EOL), Omada multi-SSID VLAN guide, Omada Cloud Essentials
- help.ui.com: Self-Hosting UniFi; netgear.com: MS108EUP specs
- openwrt.org device tables (via search index; the wiki itself blocks crawlers with Anubis)

## Not verified

- Total power draw of SG2210XMP-M2 and TL-SG108PE (only PoE budget is published).
- Exact SSID count per AP model varies by firmware; the "8 BSSIDs/radio" figure is from Ubiquiti specs, TP-Link's from the Omada VLAN guide.
- Italian retail prices are scarce: most EUR figures come from German/EU price comparators, so shipping to Italy may add a few euros.
- OpenWrt wiki pages could not be opened directly (bot protection); support status comes from indexed snippets plus the firmware selector results.
