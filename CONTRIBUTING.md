# Contributing

This repository is the single canonical home for the Proxmox playbook. Add or update content here; do not recreate the removed source repositories as parallel documentation.

## Quick path

1. Open the relevant domain index: [docs/README.md](docs/README.md).
2. Change one focused subject in the domain that owns it. Use the placement rule in [docs/repository-architecture.md](docs/repository-architecture.md#where-a-new-artifact-belongs) when unsure.
3. Update the matching README link when adding a document.
4. Run the checks below and report unavailable tools.
5. Submit one reviewable commit or pull request with the scope and evidence status.

## Where content belongs

| Content | Location |
|---|---|
| Proxmox host, guest, backup, compatibility, or retention procedure | `docs/proxmox/` |
| Windows VM build, tuning, graphics, or limits | `docs/windows/` |
| Tailscale, browser, CLI login, forwarding, or access security | `docs/remote-access/` |
| Placeholder-only Ansible automation | `ansible.cfg`, `requirements.yml`, `inventory/`, `group_vars/`, `playbooks/`, `roles/` |
| Shell, PowerShell, CMD, or XML helpers | `scripts/` and `templates/` |
| Task evidence and decision history | `odd/` |
| Repository-wide guidance | `README.md`, `CONTRIBUTING.md`, `AGENTS.md`, `docs/README.md`, `docs/repository-architecture.md` |
| Agent-tooling conventions | `docs/agents/` |
| Executable tests (when they exist) | `tests/` |
| CI workflows, issue and pull-request templates (when they exist) | `.github/` |

Keep one focused Markdown document per subject. Prefer lowercase descriptive names with hyphens. Do not add a second copy under a source-repository path, and do not create a directory for a single file.

## Evidence and safety

- Use `PASS`, `NOT RUN`, `BLOCKED`, and `NOT VERIFIED` consistently.
- Separate recorded evidence from a proposed command or future procedure.
- Do not contact or mutate a Proxmox host from a documentation-only change.
- Do not commit private keys, tokens, passwords, private IPs, private hostnames, or unredacted infrastructure identifiers.
- Treat VMIDs, storage names, credentials, bridges, and ISO paths as placeholders unless their publication is explicitly approved.
- Ansible changes remain controller-local and placeholder-only unless a separate task authorizes live execution.

## Local checks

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
        if not (md.parent / target).exists():
            raise SystemExit(f'{md}: missing {target}')
print('PASS: Markdown relative links')
PY

git diff --check
bash -n scripts/proxmox/*.sh scripts/remote-access/*
bash tests/disk-health/run.sh
bash tests/privacy-scan/run.sh
bash scripts/checks/privacy-scan.sh $(git ls-files '*.md' '*.sh' '*.yml' '*.yaml')
```

With `gh` authenticated, `bash scripts/checks/privacy-scan.sh --github` scans issue and pull request bodies and comments before publishing. The scan prints only the source, the category and the line numbers, never the matched value.

When the relevant tools are installed, also run YAML parsing, `ansible-playbook --syntax-check`, PowerShell AST parsing, `ansible-lint`, `yamllint`, and XML validation. Never install tools only to make a contribution appear verified; report `NOT RUN` with the reason.

## Pull request checklist

- [ ] The change has one clear subject and stays in the canonical repository.
- [ ] New documents are linked from the correct domain README, and new files follow the placement rule.
- [ ] The canonical copy exists once: no duplicated playbook, role default, or script body in docs.
- [ ] Evidence labels distinguish observed, blocked, and unverified work.
- [ ] Secrets and private infrastructure identifiers are absent.
- [ ] Markdown links and applicable syntax checks pass.
- [ ] The summary names what was not run and why.
