#!/bin/sh
# Daily ATA health snapshot for a Proxmox VE host.
# Logs one line per disk to /var/log/disk-health.log and alerts via syslog
# when UDMA_CRC grows since the previous run, when reallocated or pending
# sectors are non-zero, or when SMART reports a failing disk.
# Install as /usr/local/bin/disk-health.sh and run from
# /etc/cron.d/disk-health, for example: 17 6 * * * root /usr/local/bin/disk-health.sh
#
# It also snapshots temperatures: hwmon sensors (identified by their stable
# name and label, never by the hwmonN number) and the ATA temperature already
# present in SMART attribute 194, else 190. No extra smartctl call is made.
# A missing or unreadable sensor is logged as unavailable, never as critical.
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
# The alert is handed to syslog; when DISK_HEALTH_NOTIFY_CMD names an
# executable, the same alert text is also piped to it on stdin. Delivery
# itself is not verified here, and a failed notify attempt never changes
# the exit-code contract (the run continues; the failure is logged).
#
# Environment overrides exist for offline tests:
#   DISK_HEALTH_STATE, DISK_HEALTH_LOG, DISK_HEALTH_MAX_LOG_BYTES,
#   DISK_HEALTH_LOCK_WAIT, HWMON_ROOT, DISK_HEALTH_TEMP_WARN,
#   DISK_HEALTH_TEMP_CRIT, DISK_HEALTH_NOTIFY_CMD,
#   DISK_HEALTH_METRICS_FILE, DISK_HEALTH_CAPACITY,
#   DISK_HEALTH_THIN_DATA_WARN/_CRIT/_STOP,
#   DISK_HEALTH_THIN_METADATA_WARN/_CRIT/_STOP,
#   DISK_HEALTH_VG_FREE_WARN/_CRIT/_STOP, DISK_HEALTH_SBIN_DIRS
# When DISK_HEALTH_METRICS_FILE is set, the series collected in this run
# (hwmon/disk temperatures, CRC total and per-run delta, reallocated and
# pending sectors, device/alert/unknown gauges, run timestamp) are also
# written to that path in Prometheus text exposition format, via a temp
# file in the same directory renamed into place. Unset/empty means no
# file and exactly the previous behaviour. A failed metrics write is
# logged via alert() but, like the notify hook, never changes the
# exit-code contract. Runs that fail before the write leave the previous
# file untouched; its run timestamp is the staleness signal then.
# Temperature thresholds are per sensor class (defaults below): CPU/GPU
# (k10temp/amdgpu or an "edge" label) 85/90, NVMe hwmon 60/70, ATA HDD
# (SMART 194/190) 45/55, any other hwmon chip 60/70. Each class can be
# tuned with DISK_HEALTH_TEMP_CPU_WARN/_CRIT, _NVME_, _HDD_ or _GENERIC_
# (same _WARN/_CRIT suffixes). When the legacy DISK_HEALTH_TEMP_WARN
# and/or DISK_HEALTH_TEMP_CRIT is set non-empty, it overrides the
# corresponding side for every class, as before N2.
#
# Capacity (N4, Wave I): when lvs/vgs are present, two read-only reads
# (lvs data_percent/metadata_percent, vgs vg_free, machine-readable
# --noheadings --units g --nosuffix) are aggregated worst-case across
# pools/VGs (max data%, max metadata%, min VG free) and logged as one
# line per metric class (thin-data, thin-metadata, vg-free); pool/VG
# names are never read into a log, metric or alert line. Thresholds:
# thin-data percent WARN 80 / CRIT 85 / stop-tier 90, thin-metadata
# percent 50/60/80, VG free GiB below 48/24/12. WARN is log-only and
# never changes the exit code; CRIT and the stop-tier both set the
# alerted exit (1) through alert(), the stop-tier adding a
# stop_threshold= note to the same CRIT text. Per-metric overrides:
# DISK_HEALTH_THIN_DATA_WARN/_CRIT/_STOP, DISK_HEALTH_THIN_METADATA_
# WARN/_CRIT/_STOP, DISK_HEALTH_VG_FREE_WARN/_CRIT/_STOP (garbage
# values fall back to the defaults, like the N2 temperature vars).
# DISK_HEALTH_CAPACITY=off disables the reads entirely. Absent or
# unreadable lvs/vgs output is skipped silently: no alert, no unknown,
# no metrics series (a missing read is never a capacity CRIT), so
# hosts and tests without LVM tools keep the previous behaviour.
# When metrics are enabled and a read succeeds, the aggregated values
# are emitted as disk_health_thin_data_percent,
# disk_health_thin_metadata_percent and disk_health_vg_free_gib gauges.
set -u

# Cron starts jobs with a PATH that typically lacks the sbin directories,
# while on Debian/PVE smartctl lives in /usr/sbin, so a cron run resolved
# no smartctl and failed before writing any log line (B11-fix). Append
# the standard sbin dirs (never prepend: an explicitly configured PATH
# still wins). DISK_HEALTH_SBIN_DIRS overrides the appended list for
# offline tests; the default is the standard list.
PATH="${PATH:-/usr/local/bin:/usr/bin:/bin}:${DISK_HEALTH_SBIN_DIRS:-/usr/local/sbin:/usr/sbin:/sbin}"
export PATH

STATE=${DISK_HEALTH_STATE:-/var/lib/disk-health}
LOG=${DISK_HEALTH_LOG:-/var/log/disk-health.log}
MAX_LOG_BYTES=${DISK_HEALTH_MAX_LOG_BYTES:-1048576}
LOCK_WAIT=${DISK_HEALTH_LOCK_WAIT:-300}
HWMON=${HWMON_ROOT:-/sys/class/hwmon}
TEMP_WARN=${DISK_HEALTH_TEMP_WARN:-}
TEMP_CRIT=${DISK_HEALTH_TEMP_CRIT:-}
TEMP_CPU_WARN=${DISK_HEALTH_TEMP_CPU_WARN:-85}
TEMP_CPU_CRIT=${DISK_HEALTH_TEMP_CPU_CRIT:-90}
TEMP_NVME_WARN=${DISK_HEALTH_TEMP_NVME_WARN:-60}
TEMP_NVME_CRIT=${DISK_HEALTH_TEMP_NVME_CRIT:-70}
TEMP_HDD_WARN=${DISK_HEALTH_TEMP_HDD_WARN:-45}
TEMP_HDD_CRIT=${DISK_HEALTH_TEMP_HDD_CRIT:-55}
TEMP_GENERIC_WARN=${DISK_HEALTH_TEMP_GENERIC_WARN:-60}
TEMP_GENERIC_CRIT=${DISK_HEALTH_TEMP_GENERIC_CRIT:-70}
# Optional notify executable (a single command path, e.g. a wrapper);
# empty/unset means no notification attempt, exactly as before.
NOTIFY_CMD=${DISK_HEALTH_NOTIFY_CMD:-}
# Optional metrics textfile path; empty/unset means no file is written.
METRICS_FILE=${DISK_HEALTH_METRICS_FILE:-}
# Capacity reads are on by default; only the exact value off disables.
CAPACITY=${DISK_HEALTH_CAPACITY:-on}
CAP_DATA_WARN=${DISK_HEALTH_THIN_DATA_WARN:-80}
CAP_DATA_CRIT=${DISK_HEALTH_THIN_DATA_CRIT:-85}
CAP_DATA_STOP=${DISK_HEALTH_THIN_DATA_STOP:-90}
CAP_META_WARN=${DISK_HEALTH_THIN_METADATA_WARN:-50}
CAP_META_CRIT=${DISK_HEALTH_THIN_METADATA_CRIT:-60}
CAP_META_STOP=${DISK_HEALTH_THIN_METADATA_STOP:-80}
CAP_VG_WARN=${DISK_HEALTH_VG_FREE_WARN:-48}
CAP_VG_CRIT=${DISK_HEALTH_VG_FREE_CRIT:-24}
CAP_VG_STOP=${DISK_HEALTH_VG_FREE_STOP:-12}
case $TEMP_CPU_WARN in ''|*[!0-9]*) TEMP_CPU_WARN=85 ;; esac
case $TEMP_CPU_CRIT in ''|*[!0-9]*) TEMP_CPU_CRIT=90 ;; esac
case $TEMP_NVME_WARN in ''|*[!0-9]*) TEMP_NVME_WARN=60 ;; esac
case $TEMP_NVME_CRIT in ''|*[!0-9]*) TEMP_NVME_CRIT=70 ;; esac
case $TEMP_HDD_WARN in ''|*[!0-9]*) TEMP_HDD_WARN=45 ;; esac
case $TEMP_HDD_CRIT in ''|*[!0-9]*) TEMP_HDD_CRIT=55 ;; esac
case $TEMP_GENERIC_WARN in ''|*[!0-9]*) TEMP_GENERIC_WARN=60 ;; esac
case $TEMP_GENERIC_CRIT in ''|*[!0-9]*) TEMP_GENERIC_CRIT=70 ;; esac
case $TEMP_WARN in *[!0-9]*) TEMP_WARN= ;; esac
case $TEMP_CRIT in *[!0-9]*) TEMP_CRIT= ;; esac
case $CAP_DATA_WARN in ''|*[!0-9]*) CAP_DATA_WARN=80 ;; esac
case $CAP_DATA_CRIT in ''|*[!0-9]*) CAP_DATA_CRIT=85 ;; esac
case $CAP_DATA_STOP in ''|*[!0-9]*) CAP_DATA_STOP=90 ;; esac
case $CAP_META_WARN in ''|*[!0-9]*) CAP_META_WARN=50 ;; esac
case $CAP_META_CRIT in ''|*[!0-9]*) CAP_META_CRIT=60 ;; esac
case $CAP_META_STOP in ''|*[!0-9]*) CAP_META_STOP=80 ;; esac
case $CAP_VG_WARN in ''|*[!0-9]*) CAP_VG_WARN=48 ;; esac
case $CAP_VG_CRIT in ''|*[!0-9]*) CAP_VG_CRIT=24 ;; esac
case $CAP_VG_STOP in ''|*[!0-9]*) CAP_VG_STOP=12 ;; esac
[ "$CAP_DATA_CRIT" -ge "$CAP_DATA_WARN" ] || CAP_DATA_CRIT=$CAP_DATA_WARN
[ "$CAP_DATA_STOP" -ge "$CAP_DATA_CRIT" ] || CAP_DATA_STOP=$CAP_DATA_CRIT
[ "$CAP_META_CRIT" -ge "$CAP_META_WARN" ] || CAP_META_CRIT=$CAP_META_WARN
[ "$CAP_META_STOP" -ge "$CAP_META_CRIT" ] || CAP_META_STOP=$CAP_META_CRIT
[ "$CAP_VG_CRIT" -le "$CAP_VG_WARN" ] || CAP_VG_CRIT=$CAP_VG_WARN
[ "$CAP_VG_STOP" -le "$CAP_VG_CRIT" ] || CAP_VG_STOP=$CAP_VG_CRIT
[ "$TEMP_CPU_CRIT" -ge "$TEMP_CPU_WARN" ] || TEMP_CPU_CRIT=$TEMP_CPU_WARN
[ "$TEMP_NVME_CRIT" -ge "$TEMP_NVME_WARN" ] || TEMP_NVME_CRIT=$TEMP_NVME_WARN
[ "$TEMP_HDD_CRIT" -ge "$TEMP_HDD_WARN" ] || TEMP_HDD_CRIT=$TEMP_HDD_WARN
[ "$TEMP_GENERIC_CRIT" -ge "$TEMP_GENERIC_WARN" ] || TEMP_GENERIC_CRIT=$TEMP_GENERIC_WARN
LOCK=$STATE/lock
alerted=0
unknown=0
metrics_lines=""
metrics_disks=0

alert() {
    if command -v logger >/dev/null 2>&1; then
        logger -t disk-health "$1"
    else
        printf 'disk-health: %s\n' "$1" >&2
    fi
    # Fire-and-forget notify hook: pipe the alert text on stdin. A missing
    # or failing notify command is logged (never recursing into alert())
    # and must not change the exit-code contract or abort the run.
    [ -n "$NOTIFY_CMD" ] || return 0
    if ! printf '%s\n' "$1" | "$NOTIFY_CMD" >/dev/null 2>&1; then
        if command -v logger >/dev/null 2>&1; then
            logger -t disk-health "NOTIFY failed: $1"
        else
            printf 'disk-health: NOTIFY failed: %s\n' "$1" >&2
        fi
    fi
}

logline() {
    printf '%s\n' "$1" >> "$LOG" 2>/dev/null || printf 'disk-health: cannot write %s\n' "$LOG" >&2
}

millideg() {
    # Whole degrees from a millidegree reading; nothing when unreadable.
    case $1 in ''|*[!0-9]*) return 0 ;; esac
    printf '%s' "$(( $1 / 1000 ))"
}

temp_id() {
    # One bounded log token from a hwmon name or label.
    printf '%s' "$1" | tr -s '[:space:]' '_' | cut -c1-48
}

metric_label() {
    # Label-safe token: anything outside a conservative set becomes _.
    printf '%s' "$1" | tr -c 'a-zA-Z0-9_./-' '_'
}

append_metric() {
    [ -n "$METRICS_FILE" ] || return 0
    mline=$(printf '%s' "$1")
    metrics_lines="$metrics_lines$mline
"
}

write_metrics() {
    [ -n "$METRICS_FILE" ] || return 0
    case $METRICS_FILE in
        */*) mdir=${METRICS_FILE%/*}; [ -n "$mdir" ] || mdir=/ ;;
        *) mdir=. ;;
    esac
    mtmp=$(mktemp "$mdir/.disk-health-metrics.XXXXXX" 2>/dev/null) || {
        alert "UNKNOWN cannot create metrics temp in $mdir for $METRICS_FILE"
        return 0
    }
    mts=$(date +%s 2>/dev/null)
    case $mts in ''|*[!0-9]*) mts=0 ;; esac
    if ! {
        printf '# HELP disk_health_hwmon_temperature_celsius Hwmon temperature in degrees Celsius.\n'
        printf '# TYPE disk_health_hwmon_temperature_celsius gauge\n'
        printf '# HELP disk_health_disk_temperature_celsius ATA disk temperature in degrees Celsius.\n'
        printf '# TYPE disk_health_disk_temperature_celsius gauge\n'
        printf '# HELP disk_health_crc_errors_total UDMA_CRC counter absolute value.\n'
        printf '# TYPE disk_health_crc_errors_total counter\n'
        printf '# HELP disk_health_crc_errors_delta UDMA_CRC growth in this run.\n'
        printf '# TYPE disk_health_crc_errors_delta gauge\n'
        printf '# HELP disk_health_reallocated_sectors_total Reallocated sectors count.\n'
        printf '# TYPE disk_health_reallocated_sectors_total counter\n'
        printf '# HELP disk_health_pending_sectors_total Pending sectors count.\n'
        printf '# TYPE disk_health_pending_sectors_total counter\n'
        printf '# HELP disk_health_devices_total Disks with a valid SMART reading in this run.\n'
        printf '# TYPE disk_health_devices_total gauge\n'
        printf '# HELP disk_health_alert 1 when this run raised an alert condition.\n'
        printf '# TYPE disk_health_alert gauge\n'
        printf '# HELP disk_health_unknown 1 when this run had an unknown/collection error.\n'
        printf '# TYPE disk_health_unknown gauge\n'
        printf '# HELP disk_health_run_timestamp_seconds Run timestamp of the series in this file.\n'
        printf '# TYPE disk_health_run_timestamp_seconds gauge\n'
        printf '# HELP disk_health_thin_data_percent Thin-pool data usage in percent (worst pool).\n'
        printf '# TYPE disk_health_thin_data_percent gauge\n'
        printf '# HELP disk_health_thin_metadata_percent Thin-pool metadata usage in percent (worst pool).\n'
        printf '# TYPE disk_health_thin_metadata_percent gauge\n'
        printf '# HELP disk_health_vg_free_gib VG free space in GiB (smallest VG).\n'
        printf '# TYPE disk_health_vg_free_gib gauge\n'
        printf 'disk_health_devices_total %s\n' "$metrics_disks"
        printf 'disk_health_alert %s\n' "$alerted"
        printf 'disk_health_unknown %s\n' "$unknown"
        printf 'disk_health_run_timestamp_seconds %s\n' "$mts"
        printf '%s' "$metrics_lines"
    } > "$mtmp" 2>/dev/null; then
        rm -f "$mtmp"
        alert "UNKNOWN cannot write metrics temp for $METRICS_FILE"
        return 0
    fi
    if ! mv "$mtmp" "$METRICS_FILE" 2>/dev/null; then
        rm -f "$mtmp"
        alert "UNKNOWN cannot write metrics $METRICS_FILE"
    fi
}

read_hwmon() {
    if [ ! -d "$HWMON" ]; then
        logline "$(date -Is) hwmon UNKNOWN root=$HWMON unavailable"
        return 0
    fi
    seen=0
    for namefile in "$HWMON"/*/name; do
        [ -e "$namefile" ] || continue
        chip=$(temp_id "$(cat "$namefile" 2>/dev/null)")
        [ -n "$chip" ] || chip=unknown
        for input in "${namefile%/*}"/temp*_input; do
            [ -e "$input" ] || continue
            seen=$((seen + 1))
            if [ "$seen" -gt 32 ]; then
                logline "$(date -Is) hwmon UNKNOWN more than 32 sensors, remaining skipped"
                return 0
            fi
            label=$(temp_id "$(cat "${input%_input}_label" 2>/dev/null)")
            sensor=$chip
            [ -n "$label" ] && sensor="$chip/$label"
            deg=$(millideg "$(cat "$input" 2>/dev/null)")
            # Per-class thresholds; the legacy pair, when set, overrides.
            case $chip/$label in
                k10temp*|amdgpu*|*/edge) class_warn=$TEMP_CPU_WARN; class_crit=$TEMP_CPU_CRIT; class_name=cpu ;;
                nvme*) class_warn=$TEMP_NVME_WARN; class_crit=$TEMP_NVME_CRIT; class_name=nvme ;;
                *) class_warn=$TEMP_GENERIC_WARN; class_crit=$TEMP_GENERIC_CRIT; class_name=generic ;;
            esac
            [ -n "$TEMP_WARN" ] && class_warn=$TEMP_WARN
            [ -n "$TEMP_CRIT" ] && class_crit=$TEMP_CRIT
            [ "$class_crit" -ge "$class_warn" ] || class_crit=$class_warn
            if [ -n "$deg" ]; then
                append_metric "disk_health_hwmon_temperature_celsius{sensor=\"$(metric_label "$sensor")\",class=\"$class_name\"} $deg"
            fi
            if [ -z "$deg" ]; then
                logline "$(date -Is) hwmon $sensor UNKNOWN temperature unavailable"
            elif [ "$deg" -ge "$class_crit" ]; then
                alerted=1
                logline "$(date -Is) hwmon $sensor temp=${deg}C CRITICAL threshold=$class_crit"
                alert "ALERT hwmon $sensor temp=${deg}C critical threshold=$class_crit"
            elif [ "$deg" -ge "$class_warn" ]; then
                logline "$(date -Is) hwmon $sensor temp=${deg}C WARN threshold=$class_warn"
            else
                logline "$(date -Is) hwmon $sensor temp=${deg}C ok"
            fi
        done
    done
    return 0
}

fmt_scaled() {
    # Hundredths to a fixed two-decimal string (7516 -> 75.16).
    printf '%s.%02d' "$(( $1 / 100 ))" "$(( $1 % 100 ))"
}

capacity_check() {
    # $1 class label, $2 value (hundredths), $3 warn, $4 crit, $5 stop
    # (whole units), $6 direction hi|lo, $7 field name, $8 metric name.
    # WARN is log-only; CRIT and stop-tier share alerted/alert text,
    # the stop-tier only adding stop_threshold= to that text.
    append_metric "disk_health_$8 $(fmt_scaled "$2")"
    value=$(fmt_scaled "$2")
    if [ "$6" = hi ]; then
        if [ "$2" -ge $(( $5 * 100 )) ]; then
            alerted=1
            logline "$(date -Is) capacity $1 $7=$value CRITICAL threshold=$4 stop_threshold=$5"
            alert "ALERT capacity $1 $7=$value critical threshold=$4 stop_threshold=$5"
        elif [ "$2" -ge $(( $4 * 100 )) ]; then
            alerted=1
            logline "$(date -Is) capacity $1 $7=$value CRITICAL threshold=$4"
            alert "ALERT capacity $1 $7=$value critical threshold=$4"
        elif [ "$2" -ge $(( $3 * 100 )) ]; then
            logline "$(date -Is) capacity $1 $7=$value WARN threshold=$3"
        else
            logline "$(date -Is) capacity $1 $7=$value ok"
        fi
    else
        if [ "$2" -lt $(( $5 * 100 )) ]; then
            alerted=1
            logline "$(date -Is) capacity $1 $7=$value CRITICAL threshold=$4 stop_threshold=$5"
            alert "ALERT capacity $1 $7=$value critical threshold=$4 stop_threshold=$5"
        elif [ "$2" -lt $(( $4 * 100 )) ]; then
            alerted=1
            logline "$(date -Is) capacity $1 $7=$value CRITICAL threshold=$4"
            alert "ALERT capacity $1 $7=$value critical threshold=$4"
        elif [ "$2" -lt $(( $3 * 100 )) ]; then
            logline "$(date -Is) capacity $1 $7=$value WARN threshold=$3"
        else
            logline "$(date -Is) capacity $1 $7=$value ok"
        fi
    fi
}

read_capacity() {
    # Read-only and best-effort: absent/failing/garbage reads skip the
    # affected metric class entirely (no alert, no unknown, no series).
    [ "$CAPACITY" = off ] && return 0
    if command -v lvs >/dev/null 2>&1; then
        pair=$(lvs --noheadings --units g --nosuffix -o data_percent,metadata_percent 2>/dev/null | awk '
            function num(v) { return (v ~ /^[0-9]+$/ || v ~ /^[0-9]+\.[0-9]+$/) }
            { sub(/%$/, "", $1); sub(/%$/, "", $2) }
            num($1) && num($2) {
                d = int($1 * 100 + 0.5); m = int($2 * 100 + 0.5)
                if (!seen || d > maxd) maxd = d
                if (!seen || m > maxm) maxm = m
                seen = 1
            }
            END { if (seen) printf "%d %d\n", maxd, maxm }')
        case $pair in
            '') ;;
            *)
                set -- $pair
                if [ "$#" -eq 2 ]; then
                    case $1 in *[!0-9]*) pair=bad ;; esac
                    case $2 in *[!0-9]*) pair=bad ;; esac
                    if [ "$pair" != bad ]; then
                        capacity_check thin-data "$1" "$CAP_DATA_WARN" "$CAP_DATA_CRIT" "$CAP_DATA_STOP" hi percent thin_data_percent
                        capacity_check thin-metadata "$2" "$CAP_META_WARN" "$CAP_META_CRIT" "$CAP_META_STOP" hi percent thin_metadata_percent
                    fi
                fi
                ;;
        esac
    fi
    if command -v vgs >/dev/null 2>&1; then
        free=$(vgs --noheadings --units g --nosuffix -o vg_free 2>/dev/null | awk '
            function num(v) { return (v ~ /^[0-9]+$/ || v ~ /^[0-9]+\.[0-9]+$/) }
            { sub(/[Gg]$/, "", $1) }
            num($1) {
                f = int($1 * 100 + 0.5)
                if (!seen || f < minf) minf = f
                seen = 1
            }
            END { if (seen) printf "%d\n", minf }')
        case $free in
            ''|*[!0-9]*) ;;
            *) capacity_check vg-free "$free" "$CAP_VG_WARN" "$CAP_VG_CRIT" "$CAP_VG_STOP" lo free_gib vg_free_gib ;;
        esac
    fi
    return 0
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

read_hwmon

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
    temp_attr() {
        printf '%s' "$attrs" | jq -r --argjson id "$1" \
            '[.ata_smart_attributes.table[]? | select(.id==$id)][0] | if . == null then empty else (.raw.string // .raw.value // empty | tostring) end' 2>/dev/null
    }
    crc=$(attr 199); realloc=$(attr 5); pending=$(attr 197)

    hdd_temp=""
    for id in 194 190; do
        raw=$(temp_attr "$id")
        t=$(printf '%s' "$raw" | sed -n 's/[^0-9]*\([0-9][0-9]*\).*/\1/p')
        case $t in ''|*[!0-9]*) continue ;; esac
        # A packed raw.value is not a temperature; reject implausible readings.
        [ "$t" -le 150 ] || continue
        hdd_temp=$t
        break
    done
    temp_field=temp=unavailable
    temp_note=""
    temp_status=""
    if [ -n "$hdd_temp" ]; then
        hdd_warn=$TEMP_HDD_WARN; hdd_crit=$TEMP_HDD_CRIT
        [ -n "$TEMP_WARN" ] && hdd_warn=$TEMP_WARN
        [ -n "$TEMP_CRIT" ] && hdd_crit=$TEMP_CRIT
        [ "$hdd_crit" -ge "$hdd_warn" ] || hdd_crit=$hdd_warn
        temp_field=temp=${hdd_temp}C
        if [ "$hdd_temp" -ge "$hdd_crit" ]; then
            temp_status=critical
            temp_note=" TEMP-CRITICAL(threshold=$hdd_crit)"
        elif [ "$hdd_temp" -ge "$hdd_warn" ]; then
            temp_note=" TEMP-WARN(threshold=$hdd_warn)"
        fi
    fi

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

    extra=" $temp_field$temp_note$reset$corrupt"
    if ! printf '%s %s serial=%s crc=%s(+%s) realloc=%s pending=%s%s\n' \
        "$(date -Is)" "$d" "$serial" "$crc" "$delta" "$realloc" "$pending" "$extra" >> "$LOG"; then
        unknown=1
        alert "UNKNOWN $d cannot write log $LOG"
        continue
    fi

    if [ -n "$METRICS_FILE" ]; then
        device_label=$(metric_label "${d##*/}")
        append_metric "disk_health_crc_errors_total{device=\"$device_label\"} $crc"
        append_metric "disk_health_crc_errors_delta{device=\"$device_label\"} $delta"
        append_metric "disk_health_reallocated_sectors_total{device=\"$device_label\"} $realloc"
        append_metric "disk_health_pending_sectors_total{device=\"$device_label\"} $pending"
        [ -n "$hdd_temp" ] && append_metric "disk_health_disk_temperature_celsius{device=\"$device_label\"} $hdd_temp"
        metrics_disks=$((metrics_disks + 1))
    fi

    if [ "$temp_status" = critical ]; then
        alerted=1
        alert "ALERT $d serial=$serial temp=${hdd_temp}C critical threshold=$hdd_crit"
    fi

    if [ "$delta" -gt 0 ] || [ "$realloc" -gt 0 ] || [ "$pending" -gt 0 ] || [ $((st & 0xfc)) -ne 0 ]; then
        alerted=1
        alert "ALERT $d serial=$serial crc=+$delta realloc=$realloc pending=$pending smart=$((st & 0xfc))$reset"
    fi
done

read_capacity

write_metrics

if [ "$alerted" -eq 1 ] && [ "$unknown" -eq 1 ]; then exit 3; fi
if [ "$alerted" -eq 1 ]; then exit 1; fi
if [ "$unknown" -eq 1 ]; then exit 2; fi
exit 0
