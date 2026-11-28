#!/usr/bin/env bash
# Read-only verification for a Windows VM after VirtIO installation.
set -euo pipefail

VMID="${1:?usage: verify-windows-vm.sh VMID}"
NODE="${NODE:-pve-aoostart0}"

echo "=== config ==="
qm config "$VMID" | awk '/^(agent|balloon|bios|boot|cores|cpu|machine|memory|net0|sata0|sata1|scsihw|tpmstate0):/'

echo "=== agent exec ==="
qm guest exec "$VMID" -- powershell -NoProfile -Command "Get-Service QEMU-GA | Select-Object Name,Status,StartType | Format-Table -AutoSize; Get-NetAdapter | Select-Object Name,InterfaceDescription,Status | Format-Table -AutoSize"

echo "=== balloon ==="
printf 'info balloon\nquit\n' | qm monitor "$VMID"

echo "=== host status ==="
pvesh get "/nodes/$NODE/qemu/$VMID/status/current" --output-format json
