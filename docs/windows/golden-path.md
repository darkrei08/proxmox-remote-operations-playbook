# Golden path: Windows VM from zero on Proxmox VE

Lead with the boot-critical decision: Windows Setup must see VirtIO storage before it can install on a VirtIO disk. For a single VM, load `vioscsi` or `viostor` during Setup. For repeatable builds, inject the drivers into `boot.wim` and `install.wim` before generating the deployment ISO.

## 0. Pin the environment

```bash
hostname
pveversion
qm --version
```

Record PVE version, kernel, QEMU version, ISO checksums, and driver ISO version. This guide was checked against PVE 9.3.1, kernel 7.0.14-30-pve, QEMU 11.1, and virtio-win 0.1.302.

## 1. Download and verify ISOs

Official Windows ISO: use the Microsoft download page for the exact edition, language, and architecture. Record the SHA-256 on the host.

Stable VirtIO ISO:

```bash
url='https://fedorapeople.org/groups/virt/virtio-win/direct-downloads/archive-virtio/virtio-win-0.1.302-1/virtio-win-0.1.302.iso'
curl -fsSL --max-time 600 --connect-timeout 10 --retry 2 -o /mnt/pve/TrueNAS-NFS/template/iso/virtio-win-0.1.302.iso "$url"
sha256sum /mnt/pve/TrueNAS-NFS/template/iso/virtio-win-0.1.302.iso
```

Expected SHA-256:

```text
303f7ae40dad495d6ae474fdc571df58958a4dbc5c37a522d80f9a203867949d
```

Keep older ISOs unless you have verified the replacement. The test host keeps both `virtio-win-0.1.285.iso` and `virtio-win-0.1.302.iso`.

## 2. Create the VM

Use e1000 initially. It works in Windows Setup without drivers. Switch to VirtIO only after NetKVM is installed.

```bash
VMID=900
NAME=win11-template
WIN_ISO=TrueNAS-NFS:iso/Windows11_Client_x64_it-it_26300_9457.iso
VIRTIO_ISO=TrueNAS-NFS:iso/virtio-win-0.1.302.iso
STORAGE=local-lvm
BRIDGE=vmbr0

qm create "$VMID" \
  --name "$NAME" \
  --memory 8192 \
  --cores 4 \
  --sockets 1 \
  --cpu host \
  --machine pc-q35-11.1 \
  --bios ovmf \
  --ostype win11 \
  --scsihw virtio-scsi-pci \
  --net0 "e1000,bridge=$BRIDGE" \
  --efidisk0 "$STORAGE:4,efitype=4m,pre-enrolled-keys=0" \
  --tpmstate0 "$STORAGE:4,version=v2.0" \
  --ide2 "$WIN_ISO,media=cdrom" \
  --sata0 "$VIRTIO_ISO,media=cdrom" \
  --sata1 "$STORAGE:64,ssd=1" \
  --boot order=ide2 \
  --agent enabled=1 \
  --onboot 0
```

Why this shape:

| Setting | Reason |
|---|---|
| OVMF + TPM 2.0 | Required for Windows 11 and future Secure Boot decisions. |
| q35 | Modern PCIe chipset; do not change after install without a recovery plan. |
| `cpu: host` | Best performance on a single node; not portable to heterogeneous clusters. |
| e1000 first | No driver needed during Setup. |
| SATA disk first | Avoids “no disk found” before VirtIO drivers are present. |
| `virtio-scsi-pci` | Controller available for a later VirtIO disk migration, with drivers installed. |

## 3. Choose the VirtIO driver method

### Method A: Windows Setup Load driver

For one VM only:

1. Start Setup from the Windows ISO.
2. Choose Custom installation.
3. Click Load driver.
4. Browse to `D:\vioscsi\w11\AMD64` for VirtIO SCSI, or `D:\viostor\w11\AMD64` for VirtIO block.
5. Continue the installation.
6. After first boot, install VirtIO guest tools.

Advantage: minimal preparation. Limit: manual clicks and drive-letter/version-specific paths.

### Method B: autounattend with PnpCustomizationsWinPE

For repeatable unattended builds, add `Microsoft-Windows-PnpCustomizationsWinPE` to `windowsPE`. Use [templates/autounattend-virtio.xml](../../templates/autounattend-virtio.xml) as the starting point.

Important: `D:` is a placeholder. WinPE may assign a different letter. If the path is wrong, Setup fails before first boot.

Do not duplicate the same drivers with both DISM injection and `DriverPaths`. Community evidence reports Setup errors when both are used.

### Method C: DISM offline injection

Preferred for templates. Inject only the needed INF files, not the whole ISO.

```cmd
dism /Get-ImageInfo /ImageFile:C:\src\sources\boot.wim
dism /Get-ImageInfo /ImageFile:C:\src\sources\install.wim

dism /Mount-Image /ImageFile:C:\src\sources\boot.wim /Index:2 /MountDir:C:\mnt\boot
dism /Image:C:\mnt\boot /Add-Driver /Driver:E:\vioscsi\w11\AMD64\vioscsi.inf
dism /Image:C:\mnt\boot /Add-Driver /Driver:E:\viostor\w11\AMD64\viostor.inf
dism /Unmount-Image /MountDir:C:\mnt\boot /Commit

dism /Mount-Image /ImageFile:C:\src\sources\install.wim /Index:<EDITION_INDEX> /MountDir:C:\mnt\install
dism /Image:C:\mnt\install /Add-Driver /Driver:E:\vioscsi\w11\AMD64\vioscsi.inf
dism /Image:C:\mnt\install /Add-Driver /Driver:E:\viostor\w11\AMD64\viostor.inf
dism /Image:C:\mnt\install /Add-Driver /Driver:E:\NetKVM\w11\AMD64\netkvm.inf
dism /Image:C:\mnt\install /Add-Driver /Driver:E:\Balloon\w11\AMD64\balloon.inf
dism /Image:C:\mnt\install /Get-Drivers
dism /Unmount-Image /MountDir:C:\mnt\install /Commit
```

For `install.esd`, identify the edition index and export it to WIM if the local DISM cannot service ESD directly. Avoid `/Recurse` over the whole ISO because Microsoft warns it can add unnecessary packages.

## 4. First boot and guest tools

After Windows reaches the desktop, install the official guest-tools bundle:

```cmd
E:\virtio-win-guest-tools.exe /s /qn /norestart
```

It includes VirtIO drivers, SPICE components, and QEMU Guest Agent. On virtio-win 0.1.302 the MSI is under `guest-agent\qemu-ga-x86_64.msi`; older repackaged ISOs may expose it under `qga`.

For an existing VM that cannot accept typed commands, build a tiny helper ISO containing [scripts/proxmox/install-virtio-win.cmd](../../scripts/proxmox/install-virtio-win.cmd) and run it from that CD. The helper detects the VirtIO drive and runs the silent installer.

## 5. Switch NIC to VirtIO

Preserve the MAC so DHCP/host references remain stable.

```bash
oldmac=$(qm config "$VMID" | awk -F= '/^net0:/ {print $2}' | cut -d, -f1)
qm set "$VMID" --net0 "virtio=$oldmac,bridge=$BRIDGE"
```

If the VM has no VirtIO device yet, add a temporary second NIC first, install drivers, verify the adapter in Windows, then replace `net0`.

## 6. Safe host optimizations

```bash
qm set "$VMID" --agent enabled=1
qm set "$VMID" --sata1 "$STORAGE:64,ssd=1,discard=on"
```

Do not apply by default:

- CPU pinning
- NUMA tuning
- hugepages
- `cache=unsafe` or `writeback` without storage validation
- boot-disk migration to VirtIO SCSI without snapshot or backup

See [optimization-matrix.md](optimization-matrix.md) for the decision rules.

## 7. Verify

Run [scripts/proxmox/verify-windows-vm.sh](../../scripts/proxmox/verify-windows-vm.sh) from the Proxmox host, or use:

```bash
qm guest exec "$VMID" -- powershell -NoProfile -Command "Get-NetAdapter | Select-Object Name,InterfaceDescription,Status | Format-Table -AutoSize"
qm guest exec "$VMID" -- powershell -NoProfile -Command "Get-Service QEMU-GA | Select-Object Name,Status,StartType | Format-Table -AutoSize"
qm monitor "$VMID" <<'EOF'
info balloon
quit
EOF
```

Expected evidence after a successful build:

- `QEMU-GA` service running and Automatic.
- `Red Hat VirtIO Ethernet Adapter` Up.
- Red Hat drivers present for Net, System, SCSIAdapter, Display, and HIDClass.
- `info balloon` reports valid `free_mem`, `total_mem`, and page-fault counters.
