# Documentation index

This directory is the canonical documentation surface for the consolidated Proxmox playbook. Use the domain README before opening a detailed procedure. Contribution rules are in [CONTRIBUTING.md](../CONTRIBUTING.md).

## Domains

| Domain | Entry point | Scope |
|---|---|---|
| Proxmox | [docs/proxmox/README.md](proxmox/README.md) | Host access, guests, automation evidence, compatibility, backup, retention, and test status |
| Windows | [docs/windows/README.md](windows/README.md) | VM build, VirtIO, graphics, optimization, evidence, and known limits |
| Remote access | [docs/remote-access/README.md](remote-access/README.md) | Tailscale, browser access, CLI login, SSH forwarding, troubleshooting, and security |
| Document intelligence | [docs/document-intelligence/README.md](document-intelligence/README.md) | Generic Paperless-based Document Intelligence Stack: ownership, contracts, hardware profiles, licensing and downstream integration (map #63) |

Repository-level documents:

- [Repository architecture](repository-architecture.md) - decided layout, placement rule for new artifacts, README outline, and the documentation-site verdict.
- [Migration handoff](MIGRATION-HANDOFF.md) - emergency consolidation record: what was preserved, verified and left open before the development server is retired, plus the commands to resume on a new host.
- [Recovery manifest](RECOVERY-MANIFEST.json) - machine-readable refs, SHAs, backup inventory and next actions for the same handoff.
- [Agent conventions](agents/) - issue tracker, triage labels, and domain-document conventions for coding agents.

## Canonical-document rule

- Choose the location with the placement rule in [repository-architecture.md](repository-architecture.md#where-a-new-artifact-belongs). Proxmox operational documentation belongs under `docs/proxmox/`.
- Keep one focused Markdown document per subject and link it from the domain README.
- Keep executable automation under the repository's Ansible, `scripts/`, `templates/`, and role paths; explain it from the relevant domain page instead of copying it into a document.
- The source repositories were integrated and their local documentation copies were removed. Imported Git history is retained here; do not recreate a second active copy.

## Evidence labels

Use `PASS`, `NOT RUN`, `BLOCKED`, and `NOT VERIFIED` precisely. A documented command is not evidence that it was executed against a live Proxmox host.
