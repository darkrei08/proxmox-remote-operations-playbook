# Proxmox Ansible automation and evidence

Feature tracking for the authorized guide automation scaffold and documentation evidence update.

## Specs

- S1: "Create Ansible automation and update the Proxmox documentation repository. Work only in the two `woktree` worktrees. Do not run deploy or touch the Proxmox host."
- S2: "Add a minimal but complete Ansible automation scaffold" including `requirements.yml` pinning `community.proxmox` 2.1.0, configuration, inventory, variables, playbook, the seven named roles, templates, DISM helper, guide documentation, and a README link.
- S3: "Use variables and placeholders for credentials, VMIDs, storage, bridge, API token, and ISO paths. Never commit secrets."
- S4: "No real deploy. No host mutation. No Proxmox API calls."
- S5: "Add `docs/proxmox/ansible-automation.md`" and "Add a link from `docs/proxmox/README.md`" while leaving unrelated files unchanged.
- S6: "Run `git diff --check` in both worktrees" plus YAML parsing, Ansible syntax/lint checks when installed, shell syntax checks, and PowerShell syntax checking when `pwsh` is available.
- S7: "Commit each repository on branch `woktree` using Conventional Commits"; merge, push, remove both worktrees and branches, and verify no temporary worktree or `woktree` branch remains.

## Tasks

- T1 (S1-S4): Implement the guide automation scaffold and guide documentation. Route: delegated bounded writer. Commit: `ec75a5d`.
- T2 (S5): Add the documentation repository evidence page and navigation link. Route: lead. Commit: `f98d59e`.
- T3 (S6): Run the prescribed audits and fix findings. Route: lead plus writer handoff as needed. Commit: `f98d59e` (audit record included).
- T4 (S7): Commit, merge, push, remove worktrees/branches, and verify cleanup. Route: lead. Commit: `f98d59e` plus guide commit `ec75a5d`; delivered.

## Log

- L1: Read `/tmp/proxmox-woktree-directive.md` and execute it exactly. Report the requested concise result when done.
- L2: The primary documentation checkout has unrelated uncommitted work and must not be touched; the SSH matrix repository is read-only evidence.
- L3: Reconciliation 2026-12-01: scaffold files (`requirements.yml`, `ansible.cfg`, `inventory/`, `group_vars/`, `playbooks/`, `roles/`, `scripts/inject-virtio-drivers.ps1`, `docs/proxmox/ansible-automation.md`, `docs/README.md`) verified present via merge `8fe136f`; no `woktree` branches or worktrees remain; no live deploy or host mutation occurred.
