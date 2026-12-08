# OPNsense VM on Proxmox: requirements and community script status

Research for [wayfinder map #6](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/6), ticket
[#10](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/10).

Retrieval date: 2026-12-08. Evidence only; no VM was created and no network was changed.

Providers: direct HTTPS to the official documentation and the `gh` CLI for GitHub. Web search
providers (`web_search`, Exa) were unavailable in this session (no credentials), so discovery was
limited to known official URLs and GitHub.

## Official OPNsense requirements

From the hardware requirements page:

| Tier | CPU | RAM | Install target |
|---|---|---|---|
| Minimum | 1 GHz dual-core | 3 GB | SD/CF card, 4 GB minimum (nano image) |
| Reasonable | 1 GHz dual-core | 4 GB | 40 GB SSD |
| Recommended | 1.5 GHz multi-core | 8 GB | 120 GB SSD |

The minimum tier cannot run features that need disk writes (caching proxy, IDS/IPS alert
database). Each state-table entry costs about 1 kB of RAM; a caching proxy and captive portal
push CPU and disk-cache requirements up.

From the virtualization page (KVM/Proxmox is a KVM family hypervisor):

- Minimum 3 GB RAM, minimum recommended virtual disk 8 GB.
- Disable all hardware offloading in `Interfaces ‣ Settings` inside OPNsense.
- Both the legacy i440FX machine type and Q35 are supported.
- For KVM, install the QEMU guest agent from `System ‣ Firmware ‣ Plugins` (`os-qemu-guest-agent`).
- A low-memory VM is the documented cause of "File copy failed during installation".

## Community script status

Repository: `community-scripts/ProxmoxVE`, file `vm/opnsense-vm.sh`.

- Current `main` blob sha `6704a3598d11b5a62be089a597270d3187e7f0a0`, 21,731 bytes.
- Last commits touch it actively: 2026-11-30 (EFI disk allocation), 2026-11-06 (temp space check,
  EFI disk error message), 2026-11-05 (wait for the FreeBSD login prompt).
- The 2026-11-16 note that the script page was "unavailable while under maintainer review" is
  outdated: the script is live on `main` and maintained. Recheck the page before running it.

What the script does by default (`default_settings` and the `qm create` call):

| Setting | Value |
|---|---|
| Machine | i440fx (prompt allows q35) |
| BIOS | OVMF, EFI disk `efitype=4m` |
| RAM | 8192 MB, balloon disabled (`-balloon 0`) |
| Cores | 4 (prompt) |
| CPU model | prompt, default `kvm64` |
| Disk | 20 GB, `virtio-scsi-pci` |
| NIC | `virtio`, `firewall=0`, `queues=<cores>` (multiqueue) |
| Guest agent | enabled (`-agent 1`) |
| Interfaces | single bridge, or dual WAN/LAN bridges |
| Extras | optional VLAN tag and MTU, `onboot 1`, `ostype l26` |

The script's own comment states the intent: a firewall VM filters itself, so the Proxmox per-NIC
firewall is off, and virtio multiqueue is matched to the cores so routing scales past one vCPU.

## Recommended Proxmox VM settings (evidence-based)

| Setting | Recommendation | Why |
|---|---|---|
| RAM | 8 GB, room to drop to 4 GB | OPNsense recommended tier is 8 GB; the script default is 8 GB |
| Balloon | off | The script sets `-balloon 0`; memory ballooning under a firewall is not useful |
| Cores | 4 | Script default; multiqueue is sized to it |
| CPU type | `host` on a single node, else `kvm64` | No migration concern on one node; `host` exposes AES etc. |
| Machine | i440fx (default) or q35 | Both are supported by OPNsense |
| BIOS | OVMF + EFI disk | Script default |
| Disk | 20 GB SSD, virtio-scsi | OPNsense "reasonable" tier is 40 GB; 20 GB covers a basic firewall |
| NIC | virtio, multiqueue = cores, Proxmox firewall off | Script default and OPNsense guidance |
| Guest agent | on, plus `os-qemu-guest-agent` in OPNsense | OPNsense KVM documentation |
| Offloading | disabled inside OPNsense | OPNsense virtualization guidance |

## Still open

- Whether the WAN interface should be a dedicated bridge/NIC (see ticket for WAN topology).
- Actual OPNsense version to install: the 26.7 series is the current stable line (latest tag
  `26.7.11`); `27.1` is in beta.
- Storage placement on the Proxmox host (thin pool pressure is a known issue on this setup).

## Sources

| Claim | Source | Provider | Retrieved |
|---|---|---|---|
| Hardware tiers, state-table RAM cost, feature impact | [OPNsense hardware requirements](https://docs.opnsense.org/manual/hardware.html) | OPNsense official docs | 2026-12-08 |
| Virtual min 3 GB RAM / 8 GB disk, offloading, i440FX + Q35, guest agent | [OPNsense virtual & cloud-based installation](https://docs.opnsense.org/manual/virtuals.html) | OPNsense official docs | 2026-12-08 |
| Script defaults, multiqueue rationale, commit dates | [vm/opnsense-vm.sh](https://github.com/community-scripts/ProxmoxVE/blob/main/vm/opnsense-vm.sh) at `6704a35` | GitHub via `gh` | 2026-12-08 |
| Latest release tags | [opnsense/core tags](https://github.com/opnsense/core/tags) | GitHub via `gh` | 2026-12-08 |
