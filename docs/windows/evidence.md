# Evidence records

Research contract: `reusable-data-search` was read and applied conceptually. The helper `search.mjs` was not runnable in the originating session because no command tool was exposed to the researcher, so records came from Pi search and index metadata. Treat this as a material limitation.

Common `retrievedAt`: 2026-11 session, exact UTC timestamp not exposed by the search tool.

## records

| ID | citation | provider | sourceType | freshness | bounded text |
|---|---|---|---|---|---|
| R1 | [Microsoft Learn — DriverPaths (PnpCustomizationsWinPE)](https://learn.microsoft.com/en-us/windows-hardware/customize/desktop/unattend/microsoft-windows-pnpcustomizationswinpe-driverpaths) | Microsoft Learn | documentation | current | `DriverPaths`/`PathAndCredentials` in `windowsPE`; local path or UNC; unique `wcm:keyValue`. |
| R2 | [Microsoft Learn — Add Device Drivers During Windows Setup](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/add-device-drivers-to-windows-during-windows-setup) | Microsoft Learn | documentation | current | Setup searches for `autounattend.xml`; WinPE drivers can be loaded for boot-critical devices. |
| R3 | [Microsoft Learn — Add and Remove Drivers to an Offline Windows Image](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/add-and-remove-drivers-to-an-offline-windows-image?view=windows-11) | Microsoft Learn | documentation | current | `Dism /Mount-Image`, `/Apply-Unattend`, `/Get-Drivers`, `/Unmount-Image /Commit`. |
| R4 | [Microsoft Learn — DISM Driver Servicing Options](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/dism-driver-servicing-command-line-options-s14?view=windows-11) | Microsoft Learn | documentation | current | `/Add-Driver` accepts INF or directory with `/Recurse`; Microsoft warns `/Recurse` can add unnecessary packages. |
| R5 | [virtio-win KB — Driver installation](https://virtio-win.github.io/Knowledge-Base/Driver-installation.html) | virtio-win | documentation | current | Setup: Load driver → `viostor\w11\AMD64` or `vioscsi\w11\AMD64`; after boot: `NetKVM\w11\AMD64`. |
| R6 | [virtio-win KB — QEMU Guest Agent on Windows](https://virtio-win.github.io/Knowledge-Base/Qemu-ga-win.html) | virtio-win | documentation | current | ISO path `guest-agent\qemu-ga-x86_64.msi`; requires `org.qemu.guest_agent.0`. |
| R7 | [virtio-win spec](https://github.com/virtio-win/virtio-win-pkg-scripts/blob/master/virtio-win.spec) | GitHub | github | current | Official packaging includes `guest-agent/qemu-ga-i386.msi` and `qemu-ga-x86_64.msi`; driver folders include `Balloon`, `NetKVM`, `vioscsi`, `viostor`. |
| R8 | [virtio-win guest-tools installer](https://github.com/virtio-win/virtio-win-guest-tools-installer) | GitHub | github | current | Official `virtio-win-guest-tools.exe` bundle includes VirtIO drivers, SPICE components, and QEMU GA; silent `/s /qn`. |
| R9 | [virtio-win 0.1.302 release notes](https://fedorapeople.org/groups/virt/virtio-win/direct-downloads/archive-virtio/virtio-win-0.1.302-1/virtio-win.release-notes.txt) | Fedora People | web | historical | Driver build `virtio-win-prewhql-0.1-302`; QEMU GA `qemu-ga-win-110.2.3-2.el10`. |
| R10 | [virtio-win 0.1.285 package input archive](https://fedora-virt.repo.nfrance.com/virtio-win/direct-downloads/virtio-win-pkg-scripts-input/virtio-win-0.1.285-1/) | Fedora mirror | web | historical | QEMU GA `qemu-ga-win-110.0.2-1.el10`; `guest-agent` layout consistent with spec. |
| R11 | [Proxmox VE 9.3 Administration Guide](https://pve.proxmox.com/pve-docs/pve-admin-guide.pdf) | Proxmox | documentation | 2026-11-25 | VM settings, OVMF, TPM, VirtIO SCSI single, IO Thread, balloon, qemu-ga, cache/discard/SSD, PCI passthrough. |
| R12 | [Proxmox VE 9.3 release announcement](https://proxmox.com/en/about/company-details/press-releases/proxmox-virtual-environment-9-3) | Proxmox | web | 2026-11-25 | PVE 9.3: kernel 7.0, QEMU 11.1, Debian 13.8. |
| R13 | [Proxmox VE 9.0 release announcement](https://lists.proxmox.com/pipermail/pve-devel/2025-August/074402.html) | Proxmox devel | documentation | historical | 9.0 released 2025-08-05 with Debian 13 and QEMU 10.0.2. |
| R14 | [QEMU introduction](https://qemu.readthedocs.io/en/master/system/introduction.html) | QEMU | documentation | current | KVM is CPU accelerator; VirtIO is paravirtualized I/O; they are complementary. |
| R15 | [SPICE user manual](https://spice.pages.freedesktop.org/spice-space/spice-user-manual.html) | freedesktop | documentation | current | QXL is paravirtualized graphics for SPICE, mainly 2D console, clipboard, mouse, multi-monitor. |
| R16 | [QEMU virtio-gpu](https://qemu.readthedocs.io/en/v11.1.2/system/devices/virtio/virtio-gpu.html) | QEMU | documentation | v11.1.2 | virtio-gpu supports 2D; virglrenderer enables host 3D; typical Linux guest driver requirement. |
| R17 | [Linux VFIO documentation](https://docs.kernel.org/driver-api/vfio.html) | kernel.org | documentation | current | VFIO exposes physical devices to userspace/VM via IOMMU; framework is not guest-OS-specific. |
| R18 | [Ansible community.proxmox collection](https://docs.ansible.com/projects/ansible/latest/collections/community/proxmox/index.html) | Ansible | documentation | current | `community.proxmox` 2.1.0 requires `ansible-core >= 2.17`; VM/LXC/template/inventory modules. |
| R19 | [Ansible proxmox_kvm module](https://docs.ansible.com/projects/ansible/latest/collections/community/proxmox/proxmox_kvm_module.html) | Ansible | documentation | current | Creates/clones VMs, templates, cloud-init fields including `ciuser`, `sshkeys`, `ipconfig`, `citype`, `ide2`. |
| R20 | [Ansible proxmox module](https://docs.ansible.com/projects/ansible/latest/collections/community/proxmox/proxmox_module.html) | Ansible | documentation | current | LXC lifecycle with `ostemplate`, `disk`, `netif`, `unprivileged`, `pubkey`, template/clone states. |
| R21 | [Deprecated community.general.proxmox_kvm](https://docs.ansible.com/projects/ansible/latest/collections/community/general/proxmox_kvm_module.html) | Ansible | documentation | current | Old `community.general.proxmox*` FQCNs redirect; migrate to `community.proxmox.*`. |
| R22 | [Packer Proxmox integration](https://developer.hashicorp.com/packer/integrations/hashicorp/proxmox) | HashiCorp | documentation | current | `proxmox-iso` and `proxmox-clone` builders; extra ISOs and cloud-init drive. |
| R23 | [Proxmox VE 9 beta Admin Guide](https://pve.proxmox.com/pve-docs-9-beta/pve-admin-guide.pdf) | Proxmox | documentation | beta | Cloud-init Linux and Cloudbase-Init/Sysprep for Windows. |
| R24 | [Debian preseed](https://www.debian.org/releases/stable/amd64/apbs02) | Debian | documentation | stable | Automatic Debian Installer via `preseed/url`, `preseed/file`, or `auto url=...`. |
| R25 | [Fedora Kickstart docs](https://docs.fedoraproject.org/en-US/anaconda/kickstart/) | Fedora | documentation | access denied | Canonical page blocked by Anubis; keep as human reference only. |
| R26 | [cloud-init NoCloud datasource](https://docs.cloud-init.io/en/latest/reference/datasources/nocloud.html) | cloud-init | documentation | current | `user-data` + `meta-data` on `CIDATA` ISO or `ds=nocloud;s=...`. |
| R27 | [Proxmox pct.adoc](https://github.com/proxmox/pve-docs/blob/master/pct.adoc) | GitHub/Proxmox | github | current | LXC templates via GUI/`pveam`; unprivileged containers and UID mapping. |
| R28 | [sctg-development/qemu-win-virtio](https://api.github.com/repos/sctg-development/qemu-win-virtio/commits?per_page=1) | GitHub API | github | 2026-11-07 | Commit `9a3aa0a`; driver injection into WIM and `Add-VirtioDriversToWim.ps1`. |
| R29 | [jlou07/proxmox-virtio-windows](https://api.github.com/repos/jlou07/proxmox-virtio-windows/commits?per_page=1) | GitHub API | github | 2026-11-04 | Commit `1197070d`; README uses 0.1.302, q35/OVMF/virtio-scsi-single, `vioscsi\w11\amd64`, guest-agent. |
| R30 | [Pumba98/proxmox-packer-templates](https://api.github.com/repos/Pumba98/proxmox-packer-templates/commits?per_page=1) | GitHub API | github | 2026-11-27 | Commit `42c3ec5`; declares testing on PVE 9.1.2, still uses ISO 0.1.285. |
| R31 | [virtio-win/win-automation](https://api.github.com/repos/virtio-win/win-automation/commits?per_page=1) | GitHub API | github | 2026-11-13 | Commit `60ca8ff`; post-install Windows automation, not Proxmox-specific. |
| R32 | [mfgjwaterman/Packer](https://api.github.com/repos/mfgjwaterman/Packer/commits?per_page=1) | GitHub API | github | 2026-04-29 | Packer Windows on Proxmox; stale for PVE 9.3.1. |
| R33 | [TurboLab.it — Windows 11 VM Proxmox guida 2025](https://turbolab.it/virtualizzazione-535/come-installare-windows-11-vm-proxmox-guida-completa-2025-video-4333) | TurboLab.it | web | 2025-04-17 | Uses `virtio-win.iso`, `vioscsi\w11\amd64`, TPM 2.0; useful Italian source, not canonical for 9.3.1. |

## failures

- `reusable-data-search` helper `search.mjs` was read but not executed: no command tool was exposed to the researcher session.
- Crawl4AI, Firecrawl MCP, Lightpanda, BrowserOS, and Playwright were not exposed in that session.
- `fedorapeople.org` robots.txt blocked search-context fetching; 0.1.302 metadata relied on indexed content and a Fedora mirror.
- Fedora Kickstart canonical page returned Access Denied from Anubis.
- The five GitHub repositories had no published releases; only last-commit dates were available.

## truncated

Full Proxmox 9.3 PDF text, complete repository diffs, exact `install.wim` edition indexes, and full silent-switch validation for `virtio-win-guest-tools.exe` were not retrieved.

## omitted

Exact image indexes for the specific Windows ISO, complete Proxmox 9.3 sections on hugepages/pinning, video content of R33, and release dates beyond GitHub commit timestamps.
