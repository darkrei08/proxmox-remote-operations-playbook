#!/bin/sh
# Offline regression tests for scripts/proxmox/disk-health.sh.
# A fake smartctl serves JSON fixtures; no real device or SMART command runs.
# Run: sh tests/disk-health/run.sh
set -u
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
SCRIPT=$ROOT/scripts/proxmox/disk-health.sh
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
pass=0
failed=0

fail() { printf 'FAIL %s: %s\n' "$name" "$1"; failed=$((failed+1)); }
ok() { printf 'PASS %s\n' "$name"; pass=$((pass+1)); }

info='{"serial_number":"SER1","device":{"type":"ata"}}'
attrs() {
    # $1 crc, $2 realloc, $3 pending, $4 temperature; empty means absent
    t=""
    [ -n "$1" ] && t="$t{\"id\":199,\"raw\":{\"value\":$1}},"
    [ -n "$2" ] && t="$t{\"id\":5,\"raw\":{\"value\":$2}},"
    [ -n "$3" ] && t="$t{\"id\":197,\"raw\":{\"value\":$3}},"
    [ -n "${4:-}" ] && t="$t{\"id\":194,\"raw\":{\"value\":$4}},"
    printf '{"ata_smart_attributes":{"table":[%s]}}' "${t%,}"
}

# new_case NAME: fresh sandbox with a fake smartctl on PATH.
new_case() {
    name=$1
    dir=$TMP/$name
    HWMON_PATH=""; TEMP_WARN=""; TEMP_CRIT=""; NOTIFY_CMD=""; METRICS_FILE=""
    TEMP_CPU_WARN=""; TEMP_CPU_CRIT=""; TEMP_NVME_WARN=""; TEMP_NVME_CRIT=""
    TEMP_HDD_WARN=""; TEMP_HDD_CRIT=""; TEMP_GENERIC_WARN=""; TEMP_GENERIC_CRIT=""
    CAPACITY=""; CAP_DATA_WARN=""; CAP_DATA_CRIT=""; CAP_DATA_STOP=""
    CAP_META_WARN=""; CAP_META_CRIT=""; CAP_META_STOP=""
    CAP_VG_WARN=""; CAP_VG_CRIT=""; CAP_VG_STOP=""; SBIN_DIRS=""
    mkdir -p "$dir/bin" "$dir/fixture/hwmon" "$dir/state"
    cat > "$dir/bin/smartctl" <<'EOF'
#!/bin/sh
dev=""; mode=""
for a in "$@"; do
    case $a in /dev/*) dev=$a ;; -i) mode=i ;; -A) mode=A ;; --scan) mode=scan ;; --scan-open) mode=scan-open ;; esac
done
[ "$mode" = scan ] && { cat "$FIXTURE/scan"; exit 0; }
[ "$mode" = scan-open ] && { cat "$FIXTURE/scan-open" 2>/dev/null; exit 0; }
[ "$mode" = i ] && [ -f "$FIXTURE/info_rc" ] && exit "$(cat "$FIXTURE/info_rc")"
[ "$mode" = A ] && [ -f "$FIXTURE/attrs_rc" ] && { cat "$FIXTURE/A_${dev##*/}" 2>/dev/null; exit "$(cat "$FIXTURE/attrs_rc")"; }
cat "$FIXTURE/${mode}_${dev##*/}" 2>/dev/null
exit 0
EOF
    chmod +x "$dir/bin/smartctl"
    # Default lvs/vgs stubs fail, so no case can accidentally pick a real
    # lvs/vgs from the inherited PATH. Capacity cases overwrite them.
    printf '#!/bin/sh\nexit 1\n' > "$dir/bin/lvs"
    printf '#!/bin/sh\nexit 1\n' > "$dir/bin/vgs"
    chmod +x "$dir/bin/lvs" "$dir/bin/vgs"
    printf '/dev/sda -d ata # /dev/sda, ATA device\n' > "$dir/fixture/scan"
    printf '%s' "$info" > "$dir/fixture/i_sda"
}

run() {
    FIXTURE=$dir/fixture PATH=$dir/bin:$PATH \
        HWMON_ROOT=${HWMON_PATH:-$dir/fixture/hwmon} \
        DISK_HEALTH_TEMP_WARN=${TEMP_WARN:-} \
        DISK_HEALTH_TEMP_CRIT=${TEMP_CRIT:-} \
        DISK_HEALTH_TEMP_CPU_WARN=${TEMP_CPU_WARN:-} \
        DISK_HEALTH_TEMP_CPU_CRIT=${TEMP_CPU_CRIT:-} \
        DISK_HEALTH_TEMP_NVME_WARN=${TEMP_NVME_WARN:-} \
        DISK_HEALTH_TEMP_NVME_CRIT=${TEMP_NVME_CRIT:-} \
        DISK_HEALTH_TEMP_HDD_WARN=${TEMP_HDD_WARN:-} \
        DISK_HEALTH_TEMP_HDD_CRIT=${TEMP_HDD_CRIT:-} \
        DISK_HEALTH_TEMP_GENERIC_WARN=${TEMP_GENERIC_WARN:-} \
        DISK_HEALTH_TEMP_GENERIC_CRIT=${TEMP_GENERIC_CRIT:-} \
        DISK_HEALTH_STATE=$dir/state DISK_HEALTH_LOG=${LOG_PATH:-$dir/log} \
        DISK_HEALTH_LOCK_WAIT=${LOCK_WAIT:-5} \
        DISK_HEALTH_MAX_LOG_BYTES=${MAX_LOG_BYTES:-1048576} \
        DISK_HEALTH_NOTIFY_CMD=${NOTIFY_CMD:-} \
        DISK_HEALTH_METRICS_FILE=${METRICS_FILE:-} \
        DISK_HEALTH_CAPACITY=${CAPACITY:-} \
        DISK_HEALTH_THIN_DATA_WARN=${CAP_DATA_WARN:-} \
        DISK_HEALTH_THIN_DATA_CRIT=${CAP_DATA_CRIT:-} \
        DISK_HEALTH_THIN_DATA_STOP=${CAP_DATA_STOP:-} \
        DISK_HEALTH_THIN_METADATA_WARN=${CAP_META_WARN:-} \
        DISK_HEALTH_THIN_METADATA_CRIT=${CAP_META_CRIT:-} \
        DISK_HEALTH_THIN_METADATA_STOP=${CAP_META_STOP:-} \
        DISK_HEALTH_VG_FREE_WARN=${CAP_VG_WARN:-} \
        DISK_HEALTH_VG_FREE_CRIT=${CAP_VG_CRIT:-} \
        DISK_HEALTH_VG_FREE_STOP=${CAP_VG_STOP:-} \
        DISK_HEALTH_SBIN_DIRS=${SBIN_DIRS:-/usr/local/sbin:/usr/sbin:/sbin} \
        sh "$SCRIPT" >"$dir/out" 2>&1
    rc=$?
}

expect_rc() { [ "$rc" -eq "$1" ] && return 0; fail "expected exit $1, got $rc ($(cat "$dir/out"))"; return 1; }
expect_log() { grep -q -- "$1" "$dir/log" 2>/dev/null && return 0; fail "log lacks '$1'"; return 1; }

# 1 healthy ATA disk
new_case healthy
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
run
expect_rc 0 && expect_log 'crc=0(+0)' && [ "$(cat "$dir/state/SER1.crc")" = 0 ] && ok

# 2 increasing CRC counter
new_case crc-growth
printf '10\n' > "$dir/state/SER1.crc"
printf '%s' "$(attrs 12 0 0)" > "$dir/fixture/A_sda"
run
expect_rc 1 && expect_log 'crc=12(+2)' && ok

# 3 reallocated sectors
new_case realloc
printf '%s' "$(attrs 0 5 0)" > "$dir/fixture/A_sda"
run
expect_rc 1 && expect_log 'realloc=5' && ok

# 4 pending sectors
new_case pending
printf '%s' "$(attrs 0 0 3)" > "$dir/fixture/A_sda"
run
expect_rc 1 && expect_log 'pending=3' && ok

# 5 missing smartctl: check the host first, never fall through to a real one
new_case no-smartctl
if command -v smartctl >/dev/null 2>&1; then
    printf 'SKIP %s (smartctl installed on this host)\n' "$name"
else
    mkdir -p "$dir/empty"
    FIXTURE=$dir/fixture PATH=$dir/empty:/usr/bin:/bin DISK_HEALTH_STATE=$dir/state \
        DISK_HEALTH_SBIN_DIRS=$dir/no-sbin \
        DISK_HEALTH_LOG=$dir/log sh "$SCRIPT" >"$dir/out" 2>&1
    rc=$?
    expect_rc 2 && ok
fi

# 6 no devices
new_case no-devices
: > "$dir/fixture/scan"
: > "$dir/fixture/scan-open"
run
expect_rc 2 && ok

# 7 unsupported SMART attributes (no CRC attribute)
new_case unsupported-attr
printf '%s' "$(attrs '' 0 0)" > "$dir/fixture/A_sda"
run
expect_rc 2 && [ ! -e "$dir/state/SER1.crc" ] && ok

# 8 malformed SMART response
new_case malformed
printf 'this is not json' > "$dir/fixture/A_sda"
run
expect_rc 2 && ok

# 9 SMART command failure
new_case smart-failure
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
printf '2' > "$dir/fixture/attrs_rc"
printf '7\n' > "$dir/state/SER1.crc"
run
expect_rc 2 && [ "$(cat "$dir/state/SER1.crc")" = 7 ] && ok

# 10 state write failure: the state path is a regular file, so it cannot be created
new_case state-write-failure
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
rm -rf "$dir/state" && : > "$dir/state"
run
expect_rc 2 && ok

# 11 counter reset
new_case counter-reset
printf '100\n' > "$dir/state/SER1.crc"
printf '%s' "$(attrs 5 0 0)" > "$dir/fixture/A_sda"
run
expect_rc 0 && expect_log 'counter-reset(old=100)' && [ "$(cat "$dir/state/SER1.crc")" = 5 ] && ok

# 12 multiple disks: one healthy, one with pending sectors
new_case multi-disk
printf '/dev/sda -d ata # /dev/sda, ATA device\n/dev/sdb -d ata # /dev/sdb, ATA device\n' > "$dir/fixture/scan"
printf '%s' "$info" > "$dir/fixture/i_sda"
printf '%s' '{"serial_number":"SER2"}' > "$dir/fixture/i_sdb"
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
printf '%s' "$(attrs 0 0 1)" > "$dir/fixture/A_sdb"
run
expect_rc 1 && [ "$(wc -l < "$dir/log")" -eq 2 ] && [ -f "$dir/state/SER2.crc" ] && ok

# 13 concurrent execution: the lock is held, so the run must report, not race
new_case concurrency
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
( flock -x 8; sleep 3 ) 8>"$dir/state/lock" &
holder=$!
sleep 0.3
LOCK_WAIT=1 run
expect_rc 2 && ok
kill "$holder" 2>/dev/null
wait "$holder" 2>/dev/null

# 14 missing jq
new_case no-jq
rm -f "$dir/bin/jq"
FIXTURE=$dir/fixture PATH=$dir/bin DISK_HEALTH_STATE=$dir/state \
    DISK_HEALTH_SBIN_DIRS=$dir/no-sbin \
    DISK_HEALTH_LOG=$dir/log /bin/sh "$SCRIPT" >"$dir/out" 2>&1
rc=$?
expect_rc 2 && ok

# 15 bounded log rotation
new_case log-rotation
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
printf '0123456789\n' > "$dir/log"
MAX_LOG_BYTES=1 run
expect_rc 0 && [ -f "$dir/log.1" ] && [ "$(wc -l < "$dir/log")" -eq 1 ] && ok

# 16 both alert and unknown -> exit 3
new_case exit-both
printf '/dev/sda -d ata # /dev/sda, ATA device\n/dev/sdb -d ata # /dev/sdb, ATA device\n' > "$dir/fixture/scan"
printf '%s' "$info" > "$dir/fixture/i_sda"
printf '%s' "$info" > "$dir/fixture/i_sdb"
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sdb"
printf '8' > "$dir/fixture/attrs_rc"
printf 'not json' > "$dir/fixture/A_sdb"
run
expect_rc 3 && ok

# 17 log write failure
new_case log-write-failure
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
mkdir -p "$dir/logdir"
LOG_PATH=$dir/logdir run
expect_rc 2 && ok

# 18 corrupt state file is reported and reset, not trusted
new_case corrupt-state
printf 'garbage\n' > "$dir/state/SER1.crc"
printf '%s' "$(attrs 4 0 0)" > "$dir/fixture/A_sda"
run
expect_rc 2 && expect_log 'state-corrupt' && [ "$(cat "$dir/state/SER1.crc")" = 4 ] && ok

# 19 --scan reports SATA as scsi: fall back to --scan-open and keep the disk
new_case scan-open-fallback
printf '/dev/sda -d scsi # /dev/sda, SCSI device\n' > "$dir/fixture/scan"
printf '/dev/sda -d sat # /dev/sda, ATA device\n' > "$dir/fixture/scan-open"
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
run
expect_rc 0 && expect_log '/dev/sda serial=SER1' && ok

# 20 both scans empty: still fail closed with the existing message and exit code
new_case both-scans-empty
: > "$dir/fixture/scan"
: > "$dir/fixture/scan-open"
run
expect_rc 2 && grep -q 'no ATA devices found by smartctl --scan' "$dir/out" && ok
# 25 hwmon sensors are identified by name and label, not by hwmonN
new_case hwmon-sensors
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
mkdir -p "$dir/hwmon/hwmon7" "$dir/hwmon/hwmon3"
printf 'nvme\n' > "$dir/hwmon/hwmon7/name"
printf '45000\n' > "$dir/hwmon/hwmon7/temp1_input"
printf 'Composite\n' > "$dir/hwmon/hwmon7/temp1_label"
printf 'k10temp\n' > "$dir/hwmon/hwmon3/name"
printf '55000\n' > "$dir/hwmon/hwmon3/temp1_input"
HWMON_PATH=$dir/hwmon run
expect_rc 0 && expect_log 'hwmon nvme/Composite temp=45C ok' && expect_log 'hwmon k10temp temp=55C ok' && ok

# 24 missing hwmon root is unavailable, not a failure
new_case hwmon-missing
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
HWMON_PATH=$dir/no-such-hwmon run
expect_rc 0 && expect_log 'hwmon UNKNOWN root=.* unavailable' && ok

# 21 critical temperature fails the run
# (legacy DISK_HEALTH_TEMP_* pair still overrides the per-class NVMe pair)
new_case hwmon-critical
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
mkdir -p "$dir/hwmon/hwmon5"
printf 'nvme\n' > "$dir/hwmon/hwmon5/name"
printf '95000\n' > "$dir/hwmon/hwmon5/temp1_input"
printf 'Composite\n' > "$dir/hwmon/hwmon5/temp1_label"
HWMON_PATH=$dir/hwmon TEMP_WARN=70 TEMP_CRIT=80 run
expect_rc 1 && expect_log 'CRITICAL threshold=80' && ok

# 22 warning temperature logs but keeps exit 0
# (legacy pair overrides, as in case 21)
new_case hwmon-warning
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
mkdir -p "$dir/hwmon/hwmon5"
printf 'nvme\n' > "$dir/hwmon/hwmon5/name"
printf '65000\n' > "$dir/hwmon/hwmon5/temp1_input"
HWMON_PATH=$dir/hwmon TEMP_WARN=50 TEMP_CRIT=80 run
expect_rc 0 && expect_log 'WARN threshold=50' && ok

# 23 HDD temperature comes from SMART attribute 194
# 45C was below the old uniform WARN (60); it is now exactly the HDD WARN
# boundary, so the reading intent is preserved and TEMP-WARN is asserted.
# WARN stays log-only, hence exit 0.
new_case hdd-temperature
printf '%s' "$(attrs 0 0 0 45)" > "$dir/fixture/A_sda"
run
expect_rc 0 && expect_log 'temp=45C' && expect_log 'TEMP-WARN(threshold=45)' && ok

# 26 notify hook: alert text piped on stdin to the sink, once per alert
new_case notify-sink
printf '10\n' > "$dir/state/SER1.crc"
printf '%s' "$(attrs 12 0 0)" > "$dir/fixture/A_sda"
cat > "$dir/notify-sink" <<EOF
#!/bin/sh
printf 'argc=%s\n' "\$#" >> "$dir/notify.capture"
cat >> "$dir/notify.capture"
EOF
chmod +x "$dir/notify-sink"
NOTIFY_CMD=$dir/notify-sink run
expect_rc 1 && expect_log 'crc=12(+2)' && [ "$(grep -c '^argc=0$' "$dir/notify.capture")" -eq 1 ] && [ "$(grep -c 'ALERT /dev/sda serial=SER1 crc=+2' "$dir/notify.capture")" -eq 1 ] && [ "$(wc -l < "$dir/notify.capture")" -eq 2 ] && ok

# 27 notify hook failure (command exits nonzero): exit contract unchanged
new_case notify-failure
printf '10\n' > "$dir/state/SER1.crc"
printf '%s' "$(attrs 12 0 0)" > "$dir/fixture/A_sda"
cat > "$dir/notify-fail" <<'EOF'
#!/bin/sh
cat >/dev/null
exit 3
EOF
chmod +x "$dir/notify-fail"
NOTIFY_CMD=$dir/notify-fail run
expect_rc 1 && expect_log 'crc=12(+2)' && [ "$(cat "$dir/state/SER1.crc")" = 12 ] && ok

# 28 notify hook names a missing command: still alert exit, run completes
new_case notify-missing
printf '10\n' > "$dir/state/SER1.crc"
printf '%s' "$(attrs 12 0 0)" > "$dir/fixture/A_sda"
NOTIFY_CMD=$dir/no-such-notify-cmd run
expect_rc 1 && expect_log 'crc=12(+2)' && [ "$(cat "$dir/state/SER1.crc")" = 12 ] && ok

# 29 synthetic end-to-end (Wave B design): fake smartctl first on PATH,
# notify sink under the test tmpdir, fake sendmail stub proves no real
# mail path is reached (the stub records any invocation; it must not fire)
new_case notify-synthetic
printf '10\n' > "$dir/state/SER1.crc"
printf '%s' "$(attrs 12 0 0)" > "$dir/fixture/A_sda"
cat > "$dir/bin/sendmail" <<EOF
#!/bin/sh
: > "$dir/sendmail.called"
EOF
chmod +x "$dir/bin/sendmail"
cat > "$dir/notify-sink" <<EOF
#!/bin/sh
cat >> "$dir/notify.capture"
EOF
chmod +x "$dir/notify-sink"
[ -x "$dir/bin/smartctl" ] && [ -x "$dir/notify-sink" ]
NOTIFY_CMD=$dir/notify-sink run
expect_rc 1 && expect_log 'crc=12(+2)' && [ ! -e "$dir/sendmail.called" ] && [ "$(grep -c 'ALERT /dev/sda serial=SER1 crc=+2' "$dir/notify.capture")" -eq 1 ] && [ "$(wc -l < "$dir/notify.capture")" -eq 1 ] && ok

# Per-class default boundaries (N2): just below WARN = ok, at WARN =
# WARN log line with exit 0, at CRIT = CRITICAL with exit 1. CPU/GPU
# 85/90, NVMe hwmon 60/70, HDD 45/55. No legacy override is set here,
# so the per-class defaults are what is exercised.
hwmon_fixture() {
    # $1 chip name, $2 millidegrees, $3 label (may be empty)
    printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
    mkdir -p "$dir/hwmon/hwmon5"
    printf '%s\n' "$1" > "$dir/hwmon/hwmon5/name"
    printf '%s\n' "$2" > "$dir/hwmon/hwmon5/temp1_input"
    [ -n "${3:-}" ] && printf '%s\n' "$3" > "$dir/hwmon/hwmon5/temp1_label"
    return 0
}

# 30 hwmon CPU just below WARN (84C < 85): ok, exit 0
new_case cpu-below-warn
hwmon_fixture k10temp 84000 Tctl
HWMON_PATH=$dir/hwmon run
expect_rc 0 && expect_log 'hwmon k10temp/Tctl temp=84C ok' && ok

# 31 hwmon CPU at WARN (85C): WARN line, exit 0
new_case cpu-at-warn
hwmon_fixture k10temp 85000 Tctl
HWMON_PATH=$dir/hwmon run
expect_rc 0 && expect_log 'hwmon k10temp/Tctl temp=85C WARN threshold=85' && ok

# 32 hwmon CPU at CRIT (90C): CRITICAL line, exit 1
new_case cpu-at-crit
hwmon_fixture k10temp 90000 Tctl
HWMON_PATH=$dir/hwmon run
expect_rc 1 && expect_log 'hwmon k10temp/Tctl temp=90C CRITICAL threshold=90' && ok

# 33 hwmon NVMe just below WARN (59C < 60): ok, exit 0
new_case nvme-below-warn
hwmon_fixture nvme 59000 Composite
HWMON_PATH=$dir/hwmon run
expect_rc 0 && expect_log 'hwmon nvme/Composite temp=59C ok' && ok

# 34 hwmon NVMe at WARN (60C): WARN line, exit 0
new_case nvme-at-warn
hwmon_fixture nvme 60000 Composite
HWMON_PATH=$dir/hwmon run
expect_rc 0 && expect_log 'hwmon nvme/Composite temp=60C WARN threshold=60' && ok

# 35 hwmon NVMe at CRIT (70C): CRITICAL line, exit 1
new_case nvme-at-crit
hwmon_fixture nvme 70000 Composite
HWMON_PATH=$dir/hwmon run
expect_rc 1 && expect_log 'hwmon nvme/Composite temp=70C CRITICAL threshold=70' && ok

# 36 HDD SMART temperature just below WARN (44C < 45): no temp note, exit 0
new_case hdd-below-warn
printf '%s' "$(attrs 0 0 0 44)" > "$dir/fixture/A_sda"
run
expect_rc 0 && expect_log 'temp=44C' && ! grep -q 'TEMP-WARN' "$dir/log" && ! grep -q 'TEMP-CRITICAL' "$dir/log" && ok

# 37 HDD SMART temperature at WARN (45C): TEMP-WARN note, exit 0
new_case hdd-at-warn
printf '%s' "$(attrs 0 0 0 45)" > "$dir/fixture/A_sda"
run
expect_rc 0 && expect_log 'temp=45C' && expect_log 'TEMP-WARN(threshold=45)' && ok

# 38 HDD SMART temperature at CRIT (55C): TEMP-CRITICAL note, exit 1
new_case hdd-at-crit
printf '%s' "$(attrs 0 0 0 55)" > "$dir/fixture/A_sda"
run
expect_rc 1 && expect_log 'temp=55C' && expect_log 'TEMP-CRITICAL(threshold=55)' && ok

# 39 hwmon GPU (amdgpu edge) shares the CPU class: at WARN (85C), exit 0
new_case gpu-at-warn
hwmon_fixture amdgpu 85000 edge
HWMON_PATH=$dir/hwmon run
expect_rc 0 && expect_log 'hwmon amdgpu/edge temp=85C WARN threshold=85' && ok

# 40 metrics file unset (the default for every case above): no file anywhere
new_case metrics-unset
printf '%s' "$(attrs 0 0 0 37)" > "$dir/fixture/A_sda"
run
expect_rc 0 && expect_log 'crc=0(+0)' && [ ! -e "$dir/metrics.prom" ] && [ -z "$(find "$dir" -name '*.prom' -print)" ] && ok

# 41 metrics file set: Prometheus text format, no serial label, atomic rename
new_case metrics-enabled
printf '10\n' > "$dir/state/SER1.crc"
printf '%s' "$(attrs 12 0 0 37)" > "$dir/fixture/A_sda"
mkdir -p "$dir/hwmon/hwmon3"
printf 'k10temp\n' > "$dir/hwmon/hwmon3/name"
printf '55000\n' > "$dir/hwmon/hwmon3/temp1_input"
printf 'Tctl\n' > "$dir/hwmon/hwmon3/temp1_label"
METRICS_FILE=$dir/metrics.prom HWMON_PATH=$dir/hwmon run
expect_rc 1 && expect_log 'crc=12(+2)'
grep -q '^# TYPE disk_health_crc_errors_total counter$' "$dir/metrics.prom" || fail "metrics lacks TYPE counter"
grep -q '^disk_health_crc_errors_total{device="sda"} 12$' "$dir/metrics.prom" || fail "metrics lacks crc total"
grep -q '^disk_health_crc_errors_delta{device="sda"} 2$' "$dir/metrics.prom" || fail "metrics lacks crc delta"
grep -q '^disk_health_reallocated_sectors_total{device="sda"} 0$' "$dir/metrics.prom" || fail "metrics lacks realloc"
grep -q '^disk_health_pending_sectors_total{device="sda"} 0$' "$dir/metrics.prom" || fail "metrics lacks pending"
grep -q '^disk_health_disk_temperature_celsius{device="sda"} 37$' "$dir/metrics.prom" || fail "metrics lacks disk temp"
grep -q '^disk_health_hwmon_temperature_celsius{sensor="k10temp/Tctl",class="cpu"} 55$' "$dir/metrics.prom" || fail "metrics lacks hwmon temp"
grep -q '^disk_health_devices_total 1$' "$dir/metrics.prom" || fail "metrics lacks devices_total"
grep -q '^disk_health_alert 1$' "$dir/metrics.prom" || fail "metrics lacks alert gauge"
grep -q '^disk_health_unknown 0$' "$dir/metrics.prom" || fail "metrics lacks unknown gauge"
grep -Eq '^disk_health_run_timestamp_seconds [0-9]+$' "$dir/metrics.prom" || fail "metrics lacks numeric timestamp"
! grep -qvE '^(#.*|disk_health_[a-z_]+(\{[^}]*\})? [0-9]+)$' "$dir/metrics.prom" || fail "metrics has a malformed sample line"
! grep -q 'SER1' "$dir/metrics.prom" || fail "metrics leaks the serial"
for f in "$dir"/.disk-health-metrics.*; do [ -e "$f" ] && fail "leftover metrics temp $f"; done
ok

# 42 metrics path unwritable: optional side channel, exit contract unchanged
new_case metrics-write-failure
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
METRICS_FILE=$dir/no-such-dir/metrics.prom run
expect_rc 0 && expect_log 'crc=0(+0)' && [ ! -e "$dir/no-such-dir/metrics.prom" ] && ok

# Capacity fakes (N4): lvs/vgs stubs serve fixture files on PATH exactly
# like the smartctl fake. $1/%b is the lvs.out content, $2 the vgs.out.
capacity_fixture() {
    printf '%b' "$1" > "$dir/fixture/lvs.out"
    printf '%b' "$2" > "$dir/fixture/vgs.out"
    cat > "$dir/bin/lvs" <<'EOF'
#!/bin/sh
cat "$FIXTURE/lvs.out" 2>/dev/null
exit 0
EOF
    cat > "$dir/bin/vgs" <<'EOF'
#!/bin/sh
cat "$FIXTURE/vgs.out" 2>/dev/null
exit 0
EOF
    chmod +x "$dir/bin/lvs" "$dir/bin/vgs"
}

# 43 current Wave I values (data 75.16, metadata 2.66, VG free 8.00 GiB):
# the VG stop-tier fires immediately (CRIT + exit 1), data/meta stay ok.
new_case capacity-current-values
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
capacity_fixture '75.16 2.66\n' '8.00\n'
run
expect_rc 1 && expect_log 'capacity thin-data percent=75.16 ok' && expect_log 'capacity thin-metadata percent=2.66 ok' && expect_log 'capacity vg-free free_gib=8.00 CRITICAL threshold=24 stop_threshold=12' && ok

# 44 data at WARN (84) across two pools: worst pool wins, WARN is log-only
new_case capacity-data-warn
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
capacity_fixture '70.00 1.00\n84.00 2.00\n' '100.00\n'
run
expect_rc 0 && expect_log 'capacity thin-data percent=84.00 WARN threshold=80' && ! grep -q 'capacity vg-free.*WARN' "$dir/log" && ok

# 45 data at CRIT (86): alerted exit 1 and the notify sink receives it
new_case capacity-data-crit-notify
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
capacity_fixture '86.00 2.66\n' '100.00\n'
cat > "$dir/notify-sink" <<EOF
#!/bin/sh
cat >> "$dir/notify.capture"
EOF
chmod +x "$dir/notify-sink"
NOTIFY_CMD=$dir/notify-sink run
expect_rc 1 && expect_log 'capacity thin-data percent=86.00 CRITICAL threshold=85' && [ "$(grep -c 'ALERT capacity thin-data percent=86.00 critical threshold=85' "$dir/notify.capture")" -eq 1 ] && ok

# 46 metadata at CRIT (61 >= 60): alerted exit 1
new_case capacity-metadata-crit
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
capacity_fixture '10.00 61.00\n' '100.00\n'
run
expect_rc 1 && expect_log 'capacity thin-metadata percent=61.00 CRITICAL threshold=60' && ok

# 47 VG free at WARN (47 < 48) across two VGs: smallest free wins, exit kept
new_case capacity-vg-warn
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
capacity_fixture '10.00 10.00\n' '100.00\n47.00\n'
run
expect_rc 0 && expect_log 'capacity vg-free free_gib=47.00 WARN threshold=48' && ok

# 48 VG free at CRIT (23 < 24): alerted exit 1, no stop-tier note
new_case capacity-vg-crit
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
capacity_fixture '10.00 10.00\n' '23.00\n'
run
expect_rc 1 && expect_log 'capacity vg-free free_gib=23.00 CRITICAL threshold=24' && ! grep -q 'vg-free.*stop_threshold' "$dir/log" && ok

# 49 lvs/vgs genuinely absent from PATH (curated restricted PATH of
# symlinks to the tools the script needs): skip silently, exit unchanged
new_case capacity-missing
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
rm -f "$dir/bin/lvs" "$dir/bin/vgs"
mkdir -p "$dir/restricted"
for tool in jq flock date cat wc mv mktemp rm mkdir tr cut sed awk; do
    tool_path=$(command -v "$tool" 2>/dev/null) && ln -sf "$tool_path" "$dir/restricted/$tool"
done
ln -sf "$dir/bin/smartctl" "$dir/restricted/smartctl"
FIXTURE=$dir/fixture PATH=$dir/restricted HWMON_ROOT=$dir/fixture/hwmon \
    DISK_HEALTH_SBIN_DIRS=$dir/no-sbin \
    DISK_HEALTH_STATE=$dir/state DISK_HEALTH_LOG=$dir/log \
    /bin/sh "$SCRIPT" >"$dir/out" 2>&1
rc=$?
expect_rc 0 && expect_log 'crc=0(+0)' && ! grep -q 'capacity' "$dir/log" && ok

# 50 garbage lvs/vgs output: skip safely, no alert, no crash, exit kept
new_case capacity-garbage-output
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
capacity_fixture 'garbage output here\nmore garbage\n' 'not-a-number\n'
run
expect_rc 0 && expect_log 'crc=0(+0)' && ! grep -q 'capacity' "$dir/log" && ok

# 51 capacity metrics gauges when metrics enabled and reads succeed
new_case capacity-metrics
printf '%s' "$(attrs 0 0 0 37)" > "$dir/fixture/A_sda"
capacity_fixture '75.16 2.66\n' '100.00\n'
METRICS_FILE=$dir/metrics.prom run
expect_rc 0 && expect_log 'capacity thin-data percent=75.16 ok'
grep -q '^# TYPE disk_health_thin_data_percent gauge$' "$dir/metrics.prom" || fail "metrics lacks thin data TYPE"
grep -q '^disk_health_thin_data_percent 75.16$' "$dir/metrics.prom" || fail "metrics lacks thin data gauge"
grep -q '^disk_health_thin_metadata_percent 2.66$' "$dir/metrics.prom" || fail "metrics lacks thin metadata gauge"
grep -q '^disk_health_vg_free_gib 100.00$' "$dir/metrics.prom" || fail "metrics lacks vg free gauge"
ok

# 52 kill-switch DISK_HEALTH_CAPACITY=off: CRIT values produce nothing
new_case capacity-kill-switch
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
capacity_fixture '99.00 99.00\n' '1.00\n'
CAPACITY=off run
expect_rc 0 && expect_log 'crc=0(+0)' && ! grep -q 'capacity' "$dir/log" && ok

# 53 env override raises thin-data WARN/CRIT: 86% is ok under the new pair
new_case capacity-env-override
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
capacity_fixture '86.00 2.66\n' '100.00\n'
CAP_DATA_WARN=90 CAP_DATA_CRIT=95 CAP_DATA_STOP=99 run
expect_rc 0 && expect_log 'capacity thin-data percent=86.00 ok' && ok

# 54 garbage env override falls back to the default (80): 84% WARNs
new_case capacity-env-garbage
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
capacity_fixture '84.00 2.66\n' '100.00\n'
CAP_DATA_WARN=garbage run
expect_rc 0 && expect_log 'capacity thin-data percent=84.00 WARN threshold=80' && ok

# 55 cron-like PATH (B11-fix): PATH has no sbin dir and no fake bin, so
# smartctl is reachable only through the sbin list the script appends
# (DISK_HEALTH_SBIN_DIRS points it at a fake sbin; the standard default
# is proven by construction in the script, the override keeps the test
# off the real /usr/sbin). The curated cron bin holds symlinks to the
# /usr/bin-class tools the script needs. Phase 2 then proves append
# never prepend: a working fake smartctl first on PATH beats a broken
# one in the appended sbin dir.
new_case cron-path-sbin
printf '%s' "$(attrs 0 0 0)" > "$dir/fixture/A_sda"
mkdir -p "$dir/sbin" "$dir/cronbin"
for tool in jq flock date cat wc mv mktemp rm mkdir tr cut sed awk; do
    tool_path=$(command -v "$tool" 2>/dev/null) && ln -sf "$tool_path" "$dir/cronbin/$tool"
done
cp "$dir/bin/smartctl" "$dir/smartctl.good"
rm -f "$dir/bin/smartctl"
cp "$dir/smartctl.good" "$dir/sbin/smartctl"
FIXTURE=$dir/fixture PATH=$dir/cronbin HWMON_ROOT=$dir/fixture/hwmon \
    DISK_HEALTH_SBIN_DIRS=$dir/sbin \
    DISK_HEALTH_STATE=$dir/state DISK_HEALTH_LOG=$dir/log \
    /bin/sh "$SCRIPT" >"$dir/out" 2>&1
rc=$?
expect_rc 0 && expect_log 'crc=0(+0)' && [ "$(cat "$dir/state/SER1.crc")" = 0 ]
phase1_rc=$?
cp "$dir/smartctl.good" "$dir/bin/smartctl"
printf '#!/bin/sh\nexit 9\n' > "$dir/sbin/smartctl"
chmod +x "$dir/sbin/smartctl"
rm -f "$dir/state/SER1.crc" "$dir/log"
FIXTURE=$dir/fixture PATH=$dir/bin:$dir/cronbin HWMON_ROOT=$dir/fixture/hwmon \
    DISK_HEALTH_SBIN_DIRS=$dir/sbin \
    DISK_HEALTH_STATE=$dir/state DISK_HEALTH_LOG=$dir/log \
    /bin/sh "$SCRIPT" >"$dir/out" 2>&1
rc=$?
expect_rc 0 && expect_log 'crc=0(+0)' && [ "$phase1_rc" -eq 0 ] && [ "$(cat "$dir/state/SER1.crc")" = 0 ] && ok

# 56 notify wrapper modes (#167): the deploy doc must prescribe
# owner-executable root-only 0700 for both executed wrappers (the
# collector path and the smartd -M exec target), never 0600. Doc-only.
new_case notify-wrapper-mode-doc
doc=$ROOT/docs/proxmox/notification-delivery.md
if grep -q '/usr/local/bin/disk-health-notify.*mode `0700`' "$doc" \
    && grep -q -- '-M exec.*wrapper (mode `0700`' "$doc" \
    && grep -q '/usr/local/bin/smartd-notify-rootonly' "$doc" \
    && grep -A1 'wrapper mode not exactly' "$doc" | grep -q '`0700`' \
    && ! grep -q '0600' "$doc"; then
    ok
else
    fail "notification-delivery.md does not prescribe 0700 for both notify wrappers"
fi

printf '\n%s passed, %s failed\n' "$pass" "$failed"
[ "$failed" -eq 0 ]
