#!/usr/bin/env bash
set -euo pipefail

usage() {
  printf 'Usage: %s [PUBLIC_KEY_FILE]\n' "$0"
  printf '\nInstalls the ED25519 public key from PUBLIC_KEY_FILE on root@PROXMOX_HOST.\n'
  printf 'Default key file: %s\n' "$HOME/.ssh/herdr-home.pub"
  printf 'Override the host with PROXMOX_HOST=192.168.87.21.\n'
}

die() {
  printf 'error: %s\n' "$1" >&2
  exit 1
}

case "${1:-}" in
  -h|--help)
    usage
    exit 0
    ;;
esac

if [ "$#" -gt 1 ]; then
  usage >&2
  exit 2
fi

KEY_FILE=${1:-"$HOME/.ssh/herdr-home.pub"}
PROXMOX_HOST=${PROXMOX_HOST:-192.168.87.21}

[ -r "$KEY_FILE" ] || die "public key file is not readable: $KEY_FILE"
command -v awk >/dev/null || die "required command not found: awk"
command -v ssh >/dev/null || die "required command not found: ssh"
command -v ssh-keygen >/dev/null || die "required command not found: ssh-keygen"

# The source file may wrap this one public key across visual lines.
NORMALIZED_KEY=$(
  awk '
    BEGIN { key_length = 68 }
    {
      for (i = 1; i <= NF; i++) {
        if (field_count == 0) {
          key_type = $i
          field_count = 1
        } else if (length(key_data) < key_length) {
          remaining = key_length - length(key_data)
          key_data = key_data substr($i, 1, remaining)
          if (length($i) > remaining) {
            comment = substr($i, remaining + 1)
          }
        } else {
          comment = comment (comment == "" ? "" : " ") $i
        }
      }
    }
    END {
      if (field_count != 1 || key_type != "ssh-ed25519" || length(key_data) != key_length || key_data !~ /^[A-Za-z0-9+\/=]+$/ || comment == "") exit 1
      printf "%s %s %s\n", key_type, key_data, comment
    }
  ' "$KEY_FILE"
) || die "expected one ssh-ed25519 key and one comment in $KEY_FILE"

FINGERPRINT=$(printf '%s\n' "$NORMALIZED_KEY" | ssh-keygen -lf - | awk '{print $2}') ||
die "public key validation failed"
printf 'validated_fingerprint=%s\n' "$FINGERPRINT"

REMOTE_RESULT=$(
  printf '%s\n' "$NORMALIZED_KEY" |
    ssh \
      -o BatchMode=yes \
      -o IdentitiesOnly=yes \
      -o ConnectTimeout=10 \
      "root@${PROXMOX_HOST}" '
        set -eu
        install -d -m 700 /root/.ssh
        key=$(cat)
        printf "%s\n" "$key" | ssh-keygen -lf - >/dev/null

        fingerprint_output=$(printf "%s\n" "$key" | ssh-keygen -lf -) || exit 1
        set -- $fingerprint_output
        target_fingerprint=${2:-}
        [ -n "$target_fingerprint" ] || exit 1

        authorized_keys_path=/root/.ssh/authorized_keys
        managed_backend=0
        if [ -L "$authorized_keys_path" ]; then
          target=$(readlink -f "$authorized_keys_path" || true)
          if [ "$target" != "/etc/pve/priv/authorized_keys" ]; then
            printf "%s\n" "error: /root/.ssh/authorized_keys points to unexpected target ${target:-unknown}" >&2
            exit 1
          fi
          authorized_keys_path=$target
          managed_backend=1
        fi

        if [ "$managed_backend" -eq 1 ]; then
          [ -f "$authorized_keys_path" ] || { printf "%s\n" "error: Proxmox-managed target is not a regular file" >&2; exit 1; }
        else
          if [ -e "$authorized_keys_path" ] && [ ! -f "$authorized_keys_path" ]; then
            printf "%s\n" "error: /root/.ssh/authorized_keys is not a regular file" >&2
            exit 1
          fi
          touch "$authorized_keys_path"
        fi

        chmod 700 /root/.ssh
        if [ "$managed_backend" -eq 0 ]; then
          chmod 600 "$authorized_keys_path"
        fi

        verify_metadata() {
          directory_metadata=$(stat -c "%a %U %G" /root/.ssh)
          [ "$directory_metadata" = "700 root root" ] || { printf "%s\n" "error: /root/.ssh metadata=$directory_metadata" >&2; exit 1; }
          file_metadata=$(stat -c "%a %U %G" "$authorized_keys_path")
          file_owner=$(stat -c "%U %G" "$authorized_keys_path")
          if [ "$managed_backend" -eq 0 ]; then
            [ "$file_metadata" = "600 root root" ] || { printf "%s\n" "error: authorized_keys metadata=$file_metadata" >&2; exit 1; }
          else
            [ "$file_owner" = "root www-data" ] || { printf "%s\n" "error: Proxmox-managed authorized_keys owner=$file_owner (expected root www-data)" >&2; exit 1; }
          fi
        }
        verify_metadata

        authorized_fingerprints=$(ssh-keygen -lf "$authorized_keys_path" 2>/dev/null || true)
        if printf "%s\n" "$authorized_fingerprints" | awk -v f="$target_fingerprint" '\''$2 == f { found = 1 } END { exit !found }'\''; then
          printf "%s\n" key_status=present
        else
          printf "%s\n" "$key" >> "$authorized_keys_path"
          printf "%s\n" key_status=added
        fi

        verify_metadata
        if [ "$managed_backend" -eq 1 ]; then
          printf "%s\n" authorized_keys_backend=proxmox-pmxcfs
        else
          printf "%s\n" authorized_keys_backend=regular-file
        fi
        stat -c "mode=%a owner=%U group=%G" "$authorized_keys_path"
      '
) || die "remote installation failed"

printf '%s\n' "$REMOTE_RESULT"
