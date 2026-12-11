# Ansible automation evidence

This page records the placeholder-only Ansible scaffold consolidated into this repository and its verification boundary. The scaffold is documentation and local syntax material only. It does not deploy guests, mutate a Proxmox host, or call the Proxmox API.

## Automation files

The consolidated playbook contains:

- `requirements.yml` with `community.proxmox` pinned to `2.1.0`.
- `ansible.cfg`, `inventory/proxmox.ini`, and `group_vars/proxmox.yml` with controller targets and non-secret placeholders.
- `playbooks/site.yml`.
- Roles: `pve_vm`, `pve_lxc`, `guest_debian`, `guest_fedora`, `guest_arch`, `guest_windows`, and `iso_injection`.
- Templates for cloud-init NoCloud `user-data` and `meta-data`, Windows `autounattend`, Debian preseed, and Fedora Kickstart.
- `scripts/inject-virtio-drivers.ps1` for WIM VirtIO driver injection.
- This page, `docs/proxmox/ansible-automation.md`, describing usage, variables, safety boundaries, and verification status.

All credentials, VMIDs, storage names, bridge names, API tokens, and ISO paths are placeholders. Secrets are not stored in Git.

## Safe usage boundary

Review and adapt the placeholders before use. Install the pinned collection only in an explicitly controlled Ansible environment, and run syntax or lint checks locally before considering any deployment. This task did not run `ansible-galaxy`, `ansible-playbook` against an inventory, a Proxmox API request, or a deployment command.

The automation is intentionally not evidence that a live deployment works. Host mutation, guest provisioning, credential installation, and network changes remain outside this documentation task.

## Audit commands

The audit record below is limited to local repository and parser checks. No Proxmox host or guest was contacted.

- `git diff --check` in both `woktree` worktrees: PASS.
- YAML parsing of the guide's 10 YAML files with PyYAML: PASS.
- `ansible-playbook --syntax-check`: NOT RUN; `ansible-playbook` is unavailable.
- `ansible-lint` and `yamllint`: NOT RUN; both tools are unavailable. Nothing was installed.
- `bash -n` for new shell scripts: NOT APPLICABLE; no new shell scripts were added.
- PowerShell AST syntax check with `pwsh` for `scripts/inject-virtio-drivers.ps1`: PASS.
- Documentation link check for `docs/proxmox/README.md`: PASS.

Refresh 2026-12-01: `ansible-playbook`, `ansible-lint`, `yamllint` still unavailable, nothing installed. PyYAML parse ok, `bash -n` pass, `pwsh` present. Rows stay NOT RUN.

## Supplied evidence

Contenuti consolidati:

- VM guide: `docs/windows/`, `templates/`, `scripts/proxmox/`, and the Ansible scaffold at repository root.
- SSH matrix: `docs/proxmox/`, `scripts/proxmox/install-proxmox-public-key.sh`, and the related test matrix.

Non verificato: Ansible multi-host, deploy reale, setup-ai dentro Windows, Task Manager breakdown, VFIO passthrough.

RAM evidence:

- Host API `mem` ~1.81 GiB.
- Balloon `free_mem` ~6.13 GiB.
- Guest `FreePhysicalMemory` ~6.04 GiB.
- Interpret `balloon free_mem` as free memory inside the guest, not host consumption.

VM <windows-test-vmid> evidence:

- `setup-ai-windows-winutil`.
- VirtIO NIC, QEMU-GA running automatic, Red Hat VirtIO drivers, `discard=on`.

The supplied observations are recorded as evidence, not as a claim that the unverified scenarios were reproduced by this task.

## Ticket K (#35): `pve-host-baseline` (offline authoring, 2026-12-10)

Status: `OFFLINE AUTHORING + LOCAL VALIDATION ONLY`. A minimal,
self-contained tree under `ansible/` manages only configuration that
was already deployed and approved earlier. It is distinct from the
repository-root guest-provisioning scaffold above (`playbooks/site.yml`
and its roles), which is unchanged. No real host was contacted by
Ansible in this ticket; a real `--check --diff` run is a separate
approved unit (see NOT RUN below).

### Scope (approved only)

| Task | Source of approval | Behaviour |
|---|---|---|
| Install `scripts/proxmox/disk-health.sh` to `/usr/local/bin/disk-health.sh`, mode `0755`, before copying verify the controller-side SHA-256 against the pinned checksum in role defaults, `backup: true` (timestamped backup of the prior artifact on change) | Gate A in [disk-health-deployment-evidence.md](disk-health-deployment-evidence.md) | `ansible.builtin.copy`; the `*.crc` baselines under the state directory are never touched, no baseline reset |
| Create `/var/lib/disk-health`, mode `0755` | Gate A (state directory preserved; the script also creates it) | `ansible.builtin.file` |
| Single cron.d entry `17 6 * * * root /usr/local/bin/disk-health.sh` | Gate A (entry kept unchanged) | `ansible.builtin.cron` with `cron_file: disk-health`, `backup: true`; managed by entry name, so it stays a single entry |
| Assert `smartmontools` package is present | Gate A dependencies (`smartctl` required by the collector; `jq`/`flock` also required; hwmon sensors optional per the script) | `package_facts` + `assert` only, clear failure message; no install task |
| PBS verify-job read-back: `weekly-verify` exists with schedule `Sun 05:00`, outdated-after 30, read-threads 1, verify-threads 4 | Gate 2A in [pbs-restore-drill.md](pbs-restore-drill.md) section 6 | `verify-job list` / `verify-job show` read-only assertions (tag `pbs-readback`); a create task is deliberately absent, so the playbook cannot recreate the job silently; drift is reported, never repaired |

Explicitly out: sysctl/governor/KSM/swap, sshd/firewall/network,
guest configuration, retention proposals, and the Wave B temperature
threshold proposals (script constants stay as-is in the repository).

### Structure

```text
ansible/
  ansible.cfg                  entry point when run from ansible/ (retry files disabled)
  README.md                    pointer to this document
  inventory/example.ini        placeholders only (example.invalid), see warning below
  playbooks/pve-host-baseline.yml
  roles/pve_host_baseline/
    defaults/main.yml          paths, cron fields, checksum pin, Gate 2A expected fields
    tasks/main.yml             dependency assert, checksum assert, state dir, copy, cron
    tasks/pbs-readback.yml     PBS read-back only (second play, hosts: pbs)
```

### Targeting warning (read before any run)

The tracked inventory contains only `example.invalid` placeholders.
The production host (and the PBS target) may be reached only through
an operator-supplied inventory kept outside the repository, passed
explicitly with `-i`. Never commit a real hostname, address,
credential, or private inventory to Git, and never point this
playbook at a host that has not been named in the approved unit.

### Check-mode procedure and diff review

Examples are redacted placeholders; substitute the untracked
operator inventory path only inside the approved unit:

```bash
cd ansible
# Syntax only (no connection):
ansible-playbook --syntax-check -i inventory/example.ini playbooks/pve-host-baseline.yml
# Read-back only (assert/stat/package facts; no mutating task runs):
ansible-playbook -i /path/outside/repo/inventory.ini playbooks/pve-host-baseline.yml --check --diff --tags readback
# Full check mode on the real target (separate approved unit only):
ansible-playbook -i /path/outside/repo/inventory.ini playbooks/pve-host-baseline.yml --check --diff
```

Diff review process: read every `changed` result and its diff before
approving any apply run. Expected drift on an already-converged host
is none for the copy and cron tasks; any other change, or a checksum
pin mismatch, stops the run for review. The copy task fails before
copying when the controller-side script checksum differs from the
pin: update the pin only together with the reviewed script change.

### Secrets handling

No secrets in the repository. Credentials, if a future approved unit
needs them, live only in an untracked Ansible Vault file
(`ansible-vault encrypt`) supplied from outside the tree, never in
inventory, group variables, or role defaults committed here. The
current baseline needs no credential beyond the operator's existing
SSH access and `become`.

### Idempotency

`copy` compares content checksum and mode, `file` compares
state/mode, and `cron` manages the named entry in the named
cron.d file: a second converged run reports no changes for copy
and cron. The local check-mode evidence below covers the read-back
tasks only (see NOT RUN); the full-run claim rests on those module
semantics, not on a real-host run.

### Rollback per task

| Task | Rollback |
|---|---|
| Collector copy | Restore the timestamped backup Ansible kept next to `/usr/local/bin/disk-health.sh` on change (Gate A also keeps a dated host backup); verify with `sha256sum`. State `*.crc` files keep the same format in both versions, no baseline reset |
| State directory | No rollback needed: creation only; removing it would delete baselines and is never done by the playbook |
| Cron entry | Restore the timestamped backup of `/etc/cron.d/disk-health`, or remove the named entry with the same cron module; Gate A's original single line is `17 6 * * * root /usr/local/bin/disk-health.sh` |
| smartmontools assert | Read-only; nothing to roll back, and no package is installed by this baseline |
| PBS read-back | Read-only; nothing to roll back. Job removal (`verify-job remove`) remains a separate gated action, documented in the Gate 2A record, never executed by Ansible |

### Local validation (this ticket, control host only)

Ansible was not installed on the control host; it was installed into
a virtual environment under `/tmp` (ansible-core 2.22.1,
ansible-lint 26.11.1). Commands run from `ansible/` unless noted;
the localhost inventory was a throwaway file under `/tmp` targeting
`localhost` with `ansible_connection=local`, in the `[pve]` group only.

| Command | Exit | Result |
|---|---|---|
| `ansible-playbook --syntax-check -i inventory/example.ini playbooks/pve-host-baseline.yml` | 0 | PASS |
| `ansible-lint --offline playbooks/pve-host-baseline.yml roles/pve_host_baseline/` | 0 | PASS (4 initial findings fixed: role variable prefix, line length) |
| `yamllint -d relaxed` on the 4 YAML files | 0 | PASS (line-length warnings only) |
| `ansible-playbook -i /tmp/localhost.ini playbooks/pve-host-baseline.yml --check --diff --tags checksum` | 0 | PASS: source exists, SHA-256 matches the pin, `changed=0`; PBS play skipped (no `[pbs]` hosts) |
| `ansible-playbook -i /tmp/localhost.ini playbooks/pve-host-baseline.yml --check --diff --tags readback` | 2 | Expected failure on the control host only: `smartmontools` is not installed there, so the assert fires with its guidance message. This proves the read-back assert; it is not a target result. No file was created on the control host (`/usr/local/bin/disk-health.sh`, state dir, and cron file all still absent after the run) |

A full (untagged) localhost `--check --diff` was deliberately not
run: the ticket limits control-host runs to read-only tags, so the
copy/cron check-mode diffs on localhost stay `NOT RUN`.

### NOT RUN

- Real-host `--check --diff` (PVE or PBS): forbidden in this ticket; needs its own approved unit.
- Any apply (non-check) run anywhere.
- PBS read-back against a real PBS target; `verify-job show` output
  shape is asserted by regex-tolerant searches, not yet proven live.
- Second-run idempotency on a real host (argued from module semantics above).
- `git push`, merge, or tag: forbidden; the branch stays in `DEVELOPMENT` pending explicit merge authorization.

### Canonical operator inventory path (2026-12-11)

Tracked sample: `ansible/inventories/sample/hosts.ini` (groups `[pve]`/`[pbs]`, `example.invalid` placeholders only) plus `sample/group_vars/all.yml` (comments only, no active secrets).
`ansible/ansible.cfg` now defaults `inventory` to `./inventories/sample/hosts.ini`; the legacy `ansible/inventory/example.ini` is kept unchanged for back-compat with recorded validation.

Operator copy (untracked, create locally, never commit): `ansible/inventories/homelab/` (e.g. `homelab/hosts.ini`, copied from the sample shape with real values only there). `ansible/inventories/.gitignore` ignores everything (`*`) except itself and `sample/**`, so a real inventory under `inventories/` cannot be committed accidentally; pass the operator path explicitly at run time with `-i inventories/homelab/hosts.ini`.

Pattern reference: `robert-sandor/ansible-proxmox` (`inventories/sample/` tracked sample plus the same star `.gitignore` exceptions), verified online when this path was adopted. The `community.proxmox` dynamic inventory (`.proxmox.yml`) is noted as a future option only and is NOT adopted here.

A real-host `--check --diff` stays `NOT RUN` under this subsection: it remains a separate approved unit, and nothing here claims a real-host run.
