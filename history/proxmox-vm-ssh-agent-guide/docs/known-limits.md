# Known limits and decision boundaries

Read this before applying the guide to production.

## Verified locally

- Proxmox VE 9.3.1, kernel 7.0.14-30-pve, QEMU 11.1.
- Official Windows 11 ISO `CCCOMA_X64FRE_IT-IT_DV9`.
- WinUtil-modified ISO `CTOS_MODIFIED`, SHA-256 `4080d364d3e634d43fba5e0bc61f801acb7722a04cef3c0a9d5d389f0ccb56ca`.
- `virtio-win-0.1.302.iso`, SHA-256 `303f7ae40dad495d6ae474fdc571df58958a4dbc5c37a522d80f9a203867949d`.
- Old `virtio-win-0.1.285.iso` left in the same TrueNAS-NFS ISO directory.
- QEMU Guest Agent, VirtIO NIC, balloon free-page reporting, and Red Hat drivers verified in the guest.
- Host RAM pressure observed: 15 GiB swap fully used during the test window.

## Not verified locally

- Full Proxmox 9.3 Admin Guide PDF text; some advanced sections came from indexed snippets.
- Native Windows Task Manager memory breakdown after driver installation.
- Setup-time driver injection from `autounattend.xml` or DISM on this exact ISO; the XML/DISM examples are source-backed but were not executed here.
- Silent switches of `virtio-win-guest-tools.exe` beyond the observed `/s /qn /norestart` run that exited 0.
- PVE 9.3.1 live migration behavior with `cpu: host`.
- VFIO GPU passthrough on this host.

## Deliberate exclusions

- No snapshot or backup was created for the replaced VM because the user explicitly declined it.
- No CPU pinning, NUMA, hugepages, or boot-disk bus migration was applied.
- No third-party “PVE optimizer” root script was executed.
- Community Scripts are documented as community-supported provisioning aids, not official Proxmox guidance.

## Version caveat

The guide is checked against PVE 9.3.1, but a public guide ages. Before reusing commands on a newer node, re-run:

```bash
pveversion
qm --version
sha256sum <windows-iso> <virtio-iso>
pvesm list <storage> --content iso
```

Then re-check the Proxmox Admin Guide matching that version.
