#!/bin/sh
# Daily ATA health snapshot for a Proxmox VE host.
# Logs one line per disk to /var/log/disk-health.log and alerts via syslog
# when UDMA_CRC grows since the previous run, when reallocated or pending
# sectors are non-zero, or when SMART reports a failing disk.
# Install as /usr/local/bin/disk-health.sh and run from
# /etc/cron.d/disk-health, for example: 17 6 * * * root /usr/local/bin/disk-health.sh
#
# Why the host and not the guest: a storage VM with passthrough virtio-scsi
# disks sees "SMART support is: Unavailable", so it cannot watch link or
# media errors. Only the host has the real ATA devices.
#
# Dependencies: smartctl (smartmontools), jq, and flock (util-linux) for
# locking. logger is used for alerts when present. A missing dependency is a
# collection error (exit 2), never a silent success.
#
# Exit codes: 0 healthy, 1 alert, 2 unknown/collection error, 3 both.
# The alert is only handed to syslog; delivery itself is not verified here.
#
# Environment overrides exist for offline tests:
#   DISK_HEALTH_STATE, DISK_HEALTH_LOG, DISK_HEALTH_MAX_LOG_BYTES,
#   DISK_HEALTH_LOCK_WAIT
set -u

STATE=${DISK_HEALTH_STATE:-/var/lib/disk-health}
LOG=${DISK_HEALTH_LOG:-/var/log/disk-health.log}
MAX_LOG_BYTES=${DISK_HEALTH_MAX_LOG_BYTES:-1048576}
LOCK_WAIT=${DISK_HEALTH_LOCK_WAIT:-300}
LOCK=$STATE/lock
alerted=0
unknown=0

alert() {
    if command -v logger >/dev/null 2>&1; then
        logger -t disk-health "$1"
    else
        printf 'disk-health: %s\n' "$1" >&2
    fi
}

logline() {
    printf '%s\n' "$1" >> "$LOG" 2>/dev/null || printf 'disk-health: cannot write %s\n' "$LOG" >&2
}

fail() {
    printf 'disk-health: %s\n' "$1" >&2
    alert "UNKNOWN $1"
    exit 2
}

command -v smartctl >/dev/null 2>&1 || fail "smartctl not found"
command -v jq >/dev/null 2>&1 || fail "jq not found"
mkdir -p "$STATE" || fail "cannot create state dir $STATE"

# Bounded lock: wait, then report rather than run concurrently or skip silently.
command -v flock >/dev/null 2>&1 || fail "flock not found"
exec 9>"$LOCK" || fail "cannot open lock $LOCK"
flock -w "$LOCK_WAIT" 9 || fail "another disk-health run holds the lock"

if [ -f "$LOG" ] && [ "$(wc -c < "$LOG")" -gt "$MAX_LOG_BYTES" ]; then
    mv "$LOG" "$LOG.1" 2>/dev/null || unknown=1
fi

# Some hosts report SATA disks as "-d scsi" from --scan; --scan-open is the
# fallback that still exposes them as ata/sat. The first scan wins when it
# already finds devices.
ata_devices() {
    smartctl "$@" 2>/dev/null | awk '$1 ~ /^\/dev\// {dev=$1; type=""; for (i=2;i<=NF;i++) if ($i=="-d") {type=$(i+1); break} if (type=="ata" || type=="sat") print dev}'
}

devices=$(ata_devices --scan)
[ -n "$devices" ] || devices=$(ata_devices --scan-open)
[ -n "$devices" ] || fail "no ATA devices found by smartctl --scan"

for d in $devices; do
    info=$(smartctl -j -i "$d" 2>/dev/null); st=$?
    serial=$(printf '%s' "$info" | jq -r '.serial_number // empty' 2>/dev/null)
    if [ $((st & 3)) -ne 0 ] || [ -z "$serial" ]; then
        unknown=1
        logline "$(date -Is) $d UNKNOWN smartctl -i exit=$st"
        alert "UNKNOWN $d cannot read identity (smartctl exit=$st)"
        continue
    fi

    attrs=$(smartctl -j -A "$d" 2>/dev/null); st=$?
    attr() {
        printf '%s' "$attrs" | jq -r --argjson id "$1" \
            '[.ata_smart_attributes.table[]? | select(.id==$id)][0] | if . == null then empty else (.raw.value // .raw.string) end' 2>/dev/null
    }
    crc=$(attr 199); realloc=$(attr 5); pending=$(attr 197)

    # A missing attribute is unknown telemetry, not zero.
    degraded=""
    for pair in "199:$crc" "5:$realloc" "197:$pending"; do
        name=${pair%%:*}; value=${pair#*:}
        case $value in
            ''|*[!0-9]*) degraded="$degraded $name" ;;
        esac
    done
    if [ $((st & 3)) -ne 0 ] || [ -n "$degraded" ]; then
        unknown=1
        logline "$(date -Is) $d serial=$serial UNKNOWN smartctl -A exit=$st missing:${degraded:-none}"
        alert "UNKNOWN $d serial=$serial smartctl exit=$st missing:${degraded:-none}"
        # Keep the previous valid CRC baseline: do not write state here.
        continue
    fi

    f="$STATE/$serial.crc"
    old=$(cat "$f" 2>/dev/null)
    corrupt=""
    case $old in
        '') old=$crc ;;
        *[!0-9]*)
            corrupt=" state-corrupt"
            unknown=1
            alert "UNKNOWN $d corrupt state $f, resetting to $crc"
            old=$crc
            ;;
    esac
    reset=""
    if [ "$crc" -lt "$old" ]; then
        reset=" counter-reset(old=$old)"
        delta=0
    else
        delta=$((crc - old))
    fi
    if ! { tmp=$(mktemp "$STATE/.crc.XXXXXX") && printf '%s\n' "$crc" > "$tmp" && mv "$tmp" "$f"; }; then
        rm -f "${tmp:-}"
        unknown=1
        alert "UNKNOWN $d cannot write state $f"
        continue
    fi

    if ! printf '%s %s serial=%s crc=%s(+%s) realloc=%s pending=%s%s%s\n' \
        "$(date -Is)" "$d" "$serial" "$crc" "$delta" "$realloc" "$pending" "$reset" "$corrupt" >> "$LOG"; then
        unknown=1
        alert "UNKNOWN $d cannot write log $LOG"
        continue
    fi

    if [ "$delta" -gt 0 ] || [ "$realloc" -gt 0 ] || [ "$pending" -gt 0 ] || [ $((st & 0xfc)) -ne 0 ]; then
        alerted=1
        alert "ALERT $d serial=$serial crc=+$delta realloc=$realloc pending=$pending smart=$((st & 0xfc))$reset"
    fi
done

if [ "$alerted" -eq 1 ] && [ "$unknown" -eq 1 ]; then exit 3; fi
if [ "$alerted" -eq 1 ]; then exit 1; fi
if [ "$unknown" -eq 1 ]; then exit 2; fi
exit 0
