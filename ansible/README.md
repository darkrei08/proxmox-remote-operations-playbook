# pve-host-baseline

Minimal Ansible for already-approved host configuration only
(Ticket K, issue #35): the Gate A `disk-health` collector install
plus cron entry, and the Gate 2A PBS `weekly-verify` read-back.

This tree is separate from the repository-root Ansible scaffold
(`playbooks/site.yml`, guest provisioning roles), which is unchanged.

Offline authoring and local validation only until a separate
approved unit authorizes a real `--check --diff` run. Procedure,
rollback, and secrets handling:
`docs/proxmox/ansible-automation.md`.
