#!/usr/bin/env bash
# Create a Windows 11 VM scaffold with OVMF, q35, TPM, temporary e1000 NIC,
# Windows ISO on ide2, and virtio-win ISO on sata0.
set -euo pipefail

VMID="${1:?usage: create-windows-vm.sh VMID NAME WIN_ISO VIRTIO_ISO [STORAGE] [BRIDGE]}"
NAME="${2:?usage: create-windows-vm.sh VMID NAME WIN_ISO VIRTIO_ISO [STORAGE] [BRIDGE]}"
WIN_ISO="${3:?usage: create-windows-vm.sh VMID NAME WIN_ISO VIRTIO_ISO [STORAGE] [BRIDGE]}"
VIRTIO_ISO="${4:?usage: create-windows-vm.sh VMID NAME WIN_ISO VIRTIO_ISO [STORAGE] [BRIDGE]}"
STORAGE="${5:-local-lvm}"
BRIDGE="${6:-vmbr0}"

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

printf 'created VM %s (%s)\n' "$VMID" "$NAME"
printf 'next: install Windows, then run virtio-win-guest-tools.exe\n'
