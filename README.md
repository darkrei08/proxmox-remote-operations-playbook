# Proxmox Remote Operations Playbook

A consolidated local playbook for repeatable Proxmox VM operations, Windows guest builds, SSH access, and remote access to headless hosts. It keeps the source repositories' operational documents together without mixing their domain-specific procedures.

## Structure

```text
README.md
LICENSE
.gitignore
docs/
  proxmox/       # host access, automation evidence, guest inventory, and test matrix
  windows/       # Windows VM build, tuning, graphics, evidence, and limits
  remote-access/ # Tailscale, browser, CLI login, troubleshooting, and security
inventory/        # placeholder-only Ansible inventory
playbooks/        # controller-local Ansible playbooks
roles/            # placeholder-only Proxmox and guest roles
scripts/
  proxmox/       # VM creation, verification, VirtIO setup, and SSH key install
  remote-access/ # exposure audit and legacy host browser stack
templates/       # unattended Windows setup
```

## Navigation

- [Documentation index](docs/README.md)
- [Contribution guide](CONTRIBUTING.md)

### Proxmox operations

- [Proxmox operations README](docs/proxmox/README.md)
- [SSH access](docs/proxmox/access.md)
- [Ansible automation evidence](docs/proxmox/ansible-automation.md)
- [LXC capability](docs/proxmox/lxc-capability.md)
- [PBS verification](docs/proxmox/pbs-verification.md)
- [Compatibility matrix](docs/proxmox/compatibility-matrix.md)
- [Retention plan](docs/proxmox/retention-plan.md)
- [Test matrix](docs/proxmox/test-matrix.md)
- [Windows test VM](docs/proxmox/windows.md)

### Windows VM operations

- [Windows operations README](docs/windows/README.md)
- [Golden path](docs/windows/golden-path.md)
- [Optimization matrix](docs/windows/optimization-matrix.md)
- [Graphics acceleration](docs/windows/graphics-acceleration.md)
- [Evidence](docs/windows/evidence.md)
- [Known limits](docs/windows/known-limits.md)

### Remote access

- [Remote access README](docs/remote-access/README.md)
- [Network model](docs/remote-access/network-model.md)
- [Tailscale access](docs/remote-access/tailscale-access.md)
- [Browser access](docs/remote-access/browser-access.md)
- [CLI login](docs/remote-access/cli-login.md)
- [SSH forwarding and media transfer](docs/remote-access/ssh-forwarding-media.md)
- [Windows guest ports](docs/remote-access/windows-guest-ports.md)
- [Troubleshooting](docs/remote-access/troubleshooting.md)
- [Security](docs/remote-access/security.md)

## Source and history notes

This repository is the canonical documentation repository for the Proxmox playbook. It consolidates the histories and verified content from `proxmox-vm-ssh-agent-guide`, `remote-access-playbook`, and `proxmox-ssh-access-matrix`. Their local documentation copies were removed after integration; imported Git history remains available here.

The duplicated SSH access runbook was merged into [Proxmox SSH access](docs/proxmox/access.md). Its agent-specific constraints remain there; the standalone duplicate is intentionally not part of the final tree. The remote host Firefox/Xvfb path remains documented as a legacy, Docker-free and memory-constrained option.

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

grep -RInE 'proxmox-vm-ssh-agent-guide|proxmox-ssh-access-matrix|remote-access-playbook|infra-test-matrix|/root/git/personale/' docs scripts templates
# Any match outside this README's history note is a stale-reference finding.

git diff --check
bash -n scripts/proxmox/*.sh scripts/remote-access/*
command -v xmllint >/dev/null && xmllint --noout templates/autounattend-virtio.xml
```

The stale-reference grep is expected to produce no matches. `xmllint` is optional and should be reported as not run when unavailable.
