# Proxmox Remote Operations Playbook

A consolidated local playbook for repeatable Proxmox VM operations, Windows guest builds, SSH access, and remote access to headless hosts. It keeps the source repositories' operational documents together without mixing their domain-specific procedures.

## Operational status

- **Documentation-first.** This repository describes and scripts operations; it does not authorize host mutations. Live changes need a separate approved task with recorded evidence.
- **Automation is controller-local and placeholder-only.** `inventory/` and `group_vars/` contain no real hosts, addresses, or credentials.
- **Evidence labels are used precisely:** `PASS`, `NOT RUN`, `BLOCKED`, `NOT VERIFIED`. A documented command is not evidence that it was executed against a live Proxmox host.

## Architecture

Domain-first documentation under `docs/`, tool-native automation at the repository root, and one canonical home per artifact: a document describes a playbook, role, or script and links to it instead of duplicating it. The layout, the placement rule for new files, and the alternatives that were rejected are recorded in [Repository architecture](docs/repository-architecture.md).

![Repository architecture: operator reads the domain guides in docs/, which describe and link the Ansible control plane (playbooks/, roles/, inventory/) and the scripts/ and templates/ helpers; both act on the Proxmox VE host outside the repository and record outcomes in odd/ evidence](docs/assets/proxmox-playbook-architecture.svg)

_Diagram generated with [Archify](https://github.com/tt-a1i/archify). The Proxmox host is the target of approved tasks, not part of this repository._

## Technology categories

| Category | Covers | Primary home |
|---|---|---|
| Proxmox VE | Host access, VM/LXC lifecycle, backup and PBS, storage, retention | `docs/proxmox/`, `roles/pve_*`, `scripts/proxmox/` |
| Ansible | Controller-local inventory, playbooks, and reusable roles | `ansible.cfg`, `requirements.yml`, `inventory/`, `group_vars/`, `playbooks/`, `roles/` |
| Windows guests | Unattended setup, VirtIO, graphics, tuning, known limits | `docs/windows/`, `templates/`, `roles/guest_windows`, `scripts/inject-virtio-drivers.ps1` |
| Remote access | Tailscale, browser access, CLI login, SSH forwarding, security | `docs/remote-access/`, `scripts/remote-access/` |
| Shell and PowerShell helpers | Host-side verification, VM creation, driver injection | `scripts/` |

## Directory map

| Path | Purpose |
|---|---|
| `ansible.cfg`, `requirements.yml` | Ansible defaults and pinned collection requirements. |
| `inventory/`, `group_vars/` | Placeholder-only host inventory and shared variables. |
| `playbooks/` | Playbook entry points (`site.yml`). |
| `roles/` | Reusable Proxmox, guest, and ISO-injection roles with role-local templates. |
| `scripts/` | Operational helpers split by domain (`proxmox/`, `remote-access/`) plus the shared VirtIO PowerShell script. |
| `templates/` | Guest provisioning inputs that are not Ansible templates (autounattend XML). |
| `docs/` | Documentation index, architecture decision, agent conventions, and one directory per operational domain. |
| `odd/` | Task evidence and decision history (task mirrors and logs); not product documentation. |
| `.fast/` | Local tooling cache; only its `.gitignore` is tracked. |

The full tree, including conditional directories that do not exist yet, is in [Repository architecture](docs/repository-architecture.md#target-layout).

## Navigation

- [Documentation index](docs/README.md)
- [Proxmox operations](docs/proxmox/README.md)
- [Windows VM operations](docs/windows/README.md)
- [Remote access](docs/remote-access/README.md)
- [Contributing](CONTRIBUTING.md)
- [Agent notes](AGENTS.md)

Each domain README lists that domain's documents. Add a new document to its domain README, not to this page.

## Verification commands

Run from the repository root:

```bash
python3 - <<'PY'
import re
from pathlib import Path

root = Path('.')
for md in root.rglob('*.md'):
    for target in re.findall(r'\]\(([^)#]+)', md.read_text(encoding='utf-8')):
        if '://' in target or target.startswith('mailto:'):
            continue
        path = md.parent / target
        if not path.exists():
            raise SystemExit(f'{md}: missing {target}')
print('PASS: Markdown relative links')
PY

grep -RInE 'proxmox-vm-ssh-agent-guide|proxmox-ssh-access-matrix|remote-access-playbook|infra-test-matrix|git/personale/' docs scripts templates
# Any match outside this README's history note is a stale-reference finding.

git diff --check
bash -n scripts/proxmox/*.sh scripts/remote-access/*
command -v xmllint >/dev/null && xmllint --noout templates/autounattend-virtio.xml
```

The stale-reference grep is expected to produce no matches. `xmllint` is optional and should be reported as not run when unavailable.

## Source and history notes

This repository is the canonical documentation repository for the Proxmox playbook. It consolidates the histories and verified content from `proxmox-vm-ssh-agent-guide`, `remote-access-playbook`, and `proxmox-ssh-access-matrix`. Their local documentation copies were removed after integration; imported Git history remains available here.

The duplicated SSH access runbook was merged into [Proxmox SSH access](docs/proxmox/access.md). Its agent-specific constraints remain there; the standalone duplicate is intentionally not part of the final tree. The remote host Firefox/Xvfb path remains documented as a legacy, Docker-free and memory-constrained option.
