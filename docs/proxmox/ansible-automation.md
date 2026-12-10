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
