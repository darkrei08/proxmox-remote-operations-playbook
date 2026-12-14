#!/bin/bash
# Fail-closed mount guard for FileBrowser Quantum sources.
# Default (no args): check full matrix. Test mode: --check <mountpoint> <expected-substring> <ro:0|1>
set -u

check_one() {
  local mp="$1" exp="$2" ro="${3:-0}"
  local line src opts root_dev mp_dev
  line=$(findmnt -no SOURCE,OPTIONS --target "$mp" 2>/dev/null) || { echo "fbq-mountguard: findmnt failed for $mp" >&2; return 1; }
  [ -n "$line" ] || { echo "fbq-mountguard: no mount found for $mp" >&2; return 1; }
  src=$(findmnt -no SOURCE --target "$mp" 2>/dev/null)
  opts=$(findmnt -no OPTIONS --target "$mp" 2>/dev/null)
  case "$src" in
    *"$exp"*) ;;
    *) echo "fbq-mountguard: $mp source '$src' does not contain '$exp'" >&2; return 1 ;;
  esac
  if [ "$ro" = "1" ]; then
    case ",$opts," in
      *",ro,"*) ;;
      *) echo "fbq-mountguard: $mp expected ro=1, options: $opts" >&2; return 1 ;;
    esac
  else
    case ",$opts," in
      *",rw,"*) ;;
      *) echo "fbq-mountguard: $mp expected rw, options: $opts" >&2; return 1 ;;
    esac
  fi
  root_dev=$(stat -c %d /)
  mp_dev=$(stat -c %d "$mp")
  if [ "$root_dev" = "$mp_dev" ]; then
    echo "fbq-mountguard: $mp st_dev equals rootfs st_dev ($mp_dev)" >&2; return 1
  fi
  return 0
}

if [ "${1:-}" = "--check" ]; then
  check_one "${2:?mountpoint}" "${3:?expected}" "${4:-0}"
  exit $?
fi

fail=0
check_one /srv/data/media            /mnt/NAS/media            0 || fail=1
check_one /srv/data/media-distillation /mnt/NAS/media-distillation 0 || fail=1
check_one /srv/data/aria2c           /mnt/NAS/aria2c           0 || fail=1
check_one /srv/data/git              /mnt/NAS/truenas-git      0 || fail=1
check_one /srv/photos/ema            /mnt/NAS/photoes--ema     0 || fail=1
check_one /srv/photos/antonella      /mnt/NAS/photoes--antonella 0 || fail=1
check_one /srv/photos/bruno          /mnt/NAS/photoes--bruno   0 || fail=1
check_one /srv/data/immich-docker    /mnt/NAS/immich-docker    0 || fail=1
check_one /srv/data/nfs-pve          /mnt/NAS/nfs-pve          0 || fail=1
check_one /srv/data/pbs              /mnt/NAS/pbs              0 || fail=1
check_one /srv/data/zot-cache        /mnt/NAS/zot-cache        0 || fail=1
check_one /srv/data/cloud-filen      /mnt/NAS/0-Cloud-filen    0 || fail=1
if [ "$fail" = 1 ]; then
  echo "fbq-mountguard: one or more source mounts failed verification" >&2
  exit 1
fi
echo "fbq-mountguard: all 12 source mounts verified"
exit 0
