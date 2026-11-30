# Documentation index

This directory is the canonical documentation surface for the consolidated Proxmox playbook. Use the domain README before opening a detailed procedure.

## Domains

| Domain | Entry point | Scope |
|---|---|---|
| Proxmox | [docs/proxmox/README.md](proxmox/README.md) | Host access, guests, automation evidence, compatibility, backup, retention, and test status |
| Windows | [docs/windows/README.md](windows/README.md) | VM build, VirtIO, graphics, optimization, evidence, and known limits |
| Remote access | [docs/remote-access/README.md](remote-access/README.md) | Tailscale, browser access, CLI login, SSH forwarding, troubleshooting, and security |

## Canonical-document rule

- Add new Proxmox operational documentation under `docs/proxmox/`.
- Keep one focused Markdown document per subject and link it from the domain README.
- Keep executable automation under the repository's Ansible, `scripts/`, `templates/`, and role paths; explain it from the relevant domain page.
- The historical source repositories are provenance only. Do not create a second active documentation copy there.

## Evidence labels

Use `PASS`, `NOT RUN`, `BLOCKED`, and `NOT VERIFIED` precisely. A documented command is not evidence that it was executed against a live Proxmox host.
