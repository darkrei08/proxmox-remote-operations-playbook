# Repository architecture and documentation navigation

**Status:** Decided (HL-01, issue #40). Applied with no file moves: this document, the README outline, and the documentation indexes are the change.

**Evidence:** `PASS` against the tracked tree at the time of the decision. No step here touched a live host, so host evidence labels do not apply.

## Question

Which target layout, README navigation, and documentation structure should the repository adopt, starting from the existing tree and without duplicating operational configuration between docs, templates, and deployment definitions?

## Decision

1. **Keep the current top-level tree and ratify it as the target.** No `ansible/`, `proxmox/`, `docker/`, or `stacks/` directory is added now.
2. **Use native GitHub Markdown.** No MkDocs, Docusaurus, or other documentation site.
3. **Keep one canonical home per artifact.** Documentation describes an artifact and links to it; it never reproduces the full playbook, role default, or script body.
4. **Create conditional directories only when real content lands.** No empty placeholders.

## Alternatives weighed

| Alternative | Verdict | Reason |
|---|---|---|
| Keep the current tree | **Chosen** | It already follows the tool-native layout. Zero moves means existing README commands, `ansible.cfg` discovery, and every documented path keep working. |
| Minimal `docs/` reorganisation | Rejected | `docs/` is already domain-first (`proxmox/`, `windows/`, `remote-access/`). Moving files would break links for no navigation gain. |
| Full proposed architecture (`ansible/`, `proxmox/`, `docker/`, `tests/`, `.github/`) | Rejected for now | Moving the Ansible control plane under `ansible/` splits it from the root it is run from; a root `proxmox/` duplicates `docs/proxmox/` and `roles/pve_*`; the rest would be empty directories. Adopt each piece when it has content. |
| Documentation site | Rejected | It adds a build toolchain and a second navigation source for roughly 35 Markdown files that GitHub already renders, with no versioning or publishing requirement. Revisit if the docs need per-release versioning, search beyond GitHub, or a public branded site. |

## Target layout

Every tracked directory and root file, with its purpose. Files inside a directory are summarised by the directory's line.

```text
.
├── README.md                      # Front door: purpose, architecture, technology categories, status, navigation.
├── CONTRIBUTING.md                # Contribution rules: where artifacts belong, checks, pull-request expectations.
├── AGENTS.md                      # Agent entry point: issue tracker, triage labels, domain-document conventions.
├── LICENSE                        # Repository license.
├── ansible.cfg                    # Ansible defaults, so commands run from the repository root.
├── requirements.yml               # Pinned Ansible collection requirements.
├── .gitignore, .gitattributes     # Ignore rules and line-ending policy.
├── inventory/                     # Placeholder-only Ansible inventory; real hosts stay untracked.
├── group_vars/                    # Placeholder-only shared variables for the Proxmox plays.
├── playbooks/                     # Playbook entry points (`site.yml`).
├── roles/                         # Reusable Proxmox, guest, and ISO-injection roles with role-local templates.
├── scripts/
│   ├── proxmox/                   # VM creation, verification, disk health, key install, VirtIO helper.
│   ├── remote-access/             # Exposure audit and the legacy Firefox/noVNC web GUI.
│   └── inject-virtio-drivers.ps1   # Shared Windows/VirtIO driver-injection helper.
├── templates/                     # Guest provisioning inputs that are not Ansible templates (autounattend XML).
├── docs/
│   ├── README.md                  # Documentation index: domains, canonical-document rule, evidence labels.
│   ├── repository-architecture.md # This decision: layout, placement rule, README outline, site verdict.
│   ├── agents/                    # Agent-facing conventions: issue tracker, triage labels, domain docs.
│   ├── proxmox/                   # Proxmox host, guests, automation evidence, compatibility, backup, retention.
│   ├── windows/                   # Windows guest build, VirtIO, graphics, tuning, evidence, limits.
│   ├── remote-access/             # Tailscale, browser access, CLI login, SSH forwarding, security, troubleshooting.
│   └── document-intelligence/     # Generic Paperless-based Document Intelligence Stack (added with its first content, map #63 / WF-01).
├── odd/                           # Task evidence and decision history (task mirrors and logs).
└── .fast/                         # Local tooling cache; only its .gitignore is tracked.
```

Conditional entries, created only with their first real content:

```text
tests/                             # Executable tests, mirroring the code path they cover.
.github/                           # CI workflows, issue and pull-request templates.
stacks/<name>/                     # A real Compose stack: compose.yaml, .env.example, README.md.
scripts/windows/                   # Second Windows-domain script, when scripts/ root gets crowded.
```

## What stays where

- **Ansible control plane stays at the root:** `ansible.cfg`, `requirements.yml`, `inventory/`, `group_vars/`, `playbooks/`, `roles/`. It is not moved under `ansible/`.
- **Scripts stay split by operational domain:** `scripts/proxmox/` and `scripts/remote-access/`. The shared PowerShell helper stays at `scripts/` until a second Windows script justifies `scripts/windows/`.
- **`templates/` stays a root sibling of `roles/`:** it holds provisioning inputs that are not Ansible templates. Jinja templates live in `roles/*/templates/`.
- **`docs/` stays domain-first:** one directory per operational domain, each with its own README. `docs/agents/` stays under `docs/` because agent conventions are documentation, and it is indexed from `docs/README.md`.
- **`odd/` stays as task evidence:** it records what was asked and decided, and is not a second copy of product documentation.
- **No root `proxmox/`, `docker/`, `ansible/`, `tests/`, or `.github/` exists today.** The first four are rejected; the last two are conditional.

## Where a new artifact belongs

Apply the first matching rule:

1. **Executable automation?** Use the tool-native path: Ansible goes to `playbooks/`, `roles/`, `inventory/`, or `group_vars/`; shell or PowerShell goes to `scripts/<domain>/`; a provisioning input goes to `templates/`.
2. **Operational procedure, evidence, or host-specific note?** Add it to `docs/<domain>/` and link it from that domain's README.
3. **Test?** Add it to `tests/`, mirroring the code path.
4. **CI, issue template, or pull-request template?** Add it to `.github/`.
5. **Task tracking or decision history?** Add it to `odd/`.
6. **Repository-wide guidance?** Update `README.md`, `CONTRIBUTING.md`, `AGENTS.md`, or `docs/README.md`.
7. **Agent-tooling convention?** Add it to `docs/agents/`.
8. **Nothing matches?** Stop. Do not create a directory for a single file; propose the location in an issue first.

Anti-duplication rule: when a fact changes in two places, delete one. Docs link to code paths; code comments link to docs instead of embedding a procedure.

## README outline

The front door keeps exactly these sections, in this order:

1. **Title and purpose** - one paragraph.
2. **Operational status** - documentation-first scope, placeholder-only automation, evidence labels.
3. **Architecture** - short overview plus a link to this document.
4. **Technology categories** - a table of Proxmox VE, Ansible, Windows guests, remote access, and shell/PowerShell helpers, each with its primary home.
5. **Directory map** - one line per directory.
6. **Navigation** - the documentation index, the three domain entry points, contributing, and agent notes.
7. **Verification commands** - the checks that can run locally.
8. **Source and history notes** - consolidation provenance.

Detailed document lists stay in the domain READMEs. The front door indexes domains, not every file, so adding a document requires one link update instead of two.

## Documentation navigation model

```text
README.md                  # front door: what this is, status, technology, map
└── docs/README.md         # documentation index: domains, rules, evidence labels
    ├── docs/proxmox/README.md
    ├── docs/windows/README.md
    ├── docs/remote-access/README.md
    ├── docs/repository-architecture.md
    └── docs/agents/       # conventions for coding agents
```

Each level owns one job: the front door orients, the index routes, the domain README lists its documents, and the subject document holds the detail.

## Open questions

These do not block the layout decision and are left for the operator:

1. `docs/agents/` is generic agent tooling content (it describes `GLOSSARY.md` and `docs/adr/` conventions this repository does not use). Keep it as imported, tailor it to this repository, or remove it?
2. Should `tests/` and `.github/` be created now for a Markdown link check in CI, or wait until the first executable test or workflow exists?
3. Should `odd/` be linked from the documentation index, or remain internal task evidence?
