#!/bin/sh
# Daily ATA health snapshot for a Proxmox VE host.
# Logs one line per disk to /var/log/disk-health.log and alerts via syslog
# when UDMA_CRC grows since the previous run, or when reallocated or pending
# sectors are non-zero. Install as /usr/local/bin/disk-health.sh and run from
# /etc/cron.d/disk-health, for example: 17 6 * * * root /usr/local/bin/disk-health.sh
#
# Why the host and not the guest: a storage VM with passthrough virtio-scsi
# disks sees "SMART support is: Unavailable", so it cannot watch link or
# media errors. Only the host has the real ATA devices.
set -u
STATE=/var/lib/disk-health
LOG=/var/log/disk-health.log
mkdir -p "$STATE"
rc=0
for d in /dev/sd?; do
    [ -b "$d" ] || continue
    # smartctl exits with a bitmask: bits 0-1 mean no usable output, higher
    # bits report SMART command failures or a failing disk, whose attributes
    # are still worth reading and alerting on.
    info=$(smartctl -i "$d" 2>/dev/null); st=$?
    [ $((st & 3)) -eq 0 ] || continue
    serial=$(printf '%s\n' "$info" | awk -F: '/^Serial [Nn]umber:/{gsub(/ /,"",$2);print $2}')
    [ -n "$serial" ] || continue
    attrs=$(smartctl -A "$d" 2>/dev/null); st=$?
    [ $((st & 3)) -eq 0 ] || continue
    crc=$(printf '%s\n' "$attrs" | awk '$1=="199"{print $10; exit}')
    realloc=$(printf '%s\n' "$attrs" | awk '$1=="5"{print $10; exit}')
    pending=$(printf '%s\n' "$attrs" | awk '$1=="197"{print $10; exit}')
    [ -n "$crc" ] || crc=0
    [ -n "$realloc" ] || realloc=0
    [ -n "$pending" ] || pending=0
    f="$STATE/$serial.crc"
    old=$(cat "$f" 2>/dev/null)
    [ -n "$old" ] || old=$crc
    printf '%s\n' "$crc" > "$f"
    delta=$((crc - old))
    printf '%s %s serial=%s crc=%s(+%s) realloc=%s pending=%s\n' \
        "$(date -Is)" "$d" "$serial" "$crc" "$delta" "$realloc" "$pending" >> "$LOG"
    if [ "$delta" -gt 0 ] || [ "$realloc" -gt 0 ] || [ "$pending" -gt 0 ] || [ $((st & 0xfc)) -ne 0 ]; then
        logger -t disk-health "ALERT $d serial=$serial crc=+$delta realloc=$realloc pending=$pending smart=$((st & 0xfc))"
        rc=1
    fi
done
exit $rc
