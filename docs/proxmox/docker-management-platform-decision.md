# Docker Management Platform Decision

**Decision (HL-20, 2026-12-10): keep Dockhand 1.0.60 as the only Docker
management platform for this personal homelab. Compose files, Git and Ansible
remain the source of truth. Do not add a second controller. Komodo is the
documented replacement if the use stops being personal or the BSL terms stop
covering it.**

Dockhand is source-available under the Business Source License 1.1 (BSL 1.1),
not open source. That is acceptable for personal homelab use, which the license
grants for free, but it is the reason for the re-evaluation triggers below.

## Context

- One Docker host is in use today. `docker compose ls` shows 9 running
  projects whose compose files live in separate Git repositories, not in one
  stacks directory.
- Dockhand is already running as `managerdocker-dockhand`
  (`fnsys/dockhand:latest`, running version 1.0.60), with
  `STACKS_DIR=/opt/stacks` (host `<operator-repo-root>/docker/stacks`) and the
  host Docker socket mounted.
- No other Docker controller is running on this host. The no-two-controllers rule
  is per host and is satisfied here; a separate Dockhand (`dockhand`, `/opt/dockhand`,
  port 5002) runs on the application-stack Docker host inventoried in
  [docker-inventory.md](docker-inventory.md). This decision keeps both hosts at one
  controller each.
- The deployment is personal (`<operator-repo-root>/...`), so the BSL
  Additional Use Grant covers it.

## Candidates and pinned versions

| Candidate | Version read | License family |
|---|---|---|
| Dockhand | `v1.0.60` | BSL 1.1 (source-available) |
| Komodo | `v2.3.4` | GPL-3.0 (open source) |
| Dockge | `1.5.0` | MIT (open source) |
| Arcane | `v3.3.0` | BSD-3-Clause (open source) |
| Dokploy | `v0.31.9` | Apache-2.0 + DSAL 1.0 for `/proprietary` |
| Portainer CE | `2.45.5` | zlib (open source) |
| Compose + Git + Ansible | host toolchain | Compose Apache-2.0; Ansible GPL-3.0 |

`NOT VERIFIED` means the feature could not be confirmed from the pinned sources read
for this decision. It does not mean the feature is absent. Docs sites were not read; the matrix is
built from repository READMEs, LICENSE files, selected Komodo docs, and the
local host inventory listed under Sources.

## Matrix 1: operating model

| Candidate | Existing stacks | Multi-host / agent | Docker socket | Footprint | Offline recovery | Lock-in |
|---|---|---|---|---|---|---|
| Dockhand 1.0.60 | Partial: containers visible; stack management is under `STACKS_DIR` [S1][S14] | Yes / agent, TCP or socket [S1] | Host socket in current deployment; agent is the alternative [S1][S14] | 1 container; SQLite or PostgreSQL [S1] | Stacks stay on disk; UI state in its data volume, Restic restore [S1][S14] | Medium: BSL, UI database |
| Komodo 2.3.4 | Partial: stacks defined in Core, can sync from Git [S5] | Yes, no server limit / Periphery [S3] | Periphery needs the host socket; Core runs centrally [S3][S5] | Core + MongoDB + Periphery per host [S3][S5] | Scheduled database backup and restore [S5] | Medium: Mongo-backed config |
| Dockge 1.5.0 | Yes, but compose files must move into its stacks dir [S6] | Yes / agents since 1.4.0 [S6] | Host socket via deployment [S6] | Light, 1 container; exact footprint NOT VERIFIED | Stacks on disk; UI state NOT VERIFIED | Low: file-based |
| Arcane 3.3.0 | NOT VERIFIED | Yes / agent compose example [S8] | NOT VERIFIED | Server + agent [S8] | NOT VERIFIED | NOT VERIFIED |
| Dokploy 0.31.9 | Partial: compose/Swarm supported, organized as projects [S10] | Yes / agent not documented; remote servers and Swarm [S10] | NOT VERIFIED | PaaS control plane plus Traefik; exact services NOT VERIFIED [S10] | Self-backup to S3 [S10] | High: PaaS model and proprietary dirs |
| Portainer CE 2.45.5 | Yes for containers and stacks; GitOps is Business Edition [S12] | Yes / agents and edge [S12] | Agent or socket mode: NOT VERIFIED | Light footprint: NOT VERIFIED | NOT VERIFIED | Medium: CE is feature-gated |
| Compose + Git + Ansible | Full: already file-based [S14] | Ansible over SSH, no Docker controller | None exposed by a web UI | None extra | Full: Git plus files | None |

## Matrix 2: workflow

| Candidate | Git deploy / GitOps / webhooks | Rollback | Image updates | Vulnerability scan | Secrets | API / CLI | Ansible and Pi fit | Backup of management state |
|---|---|---|---|---|---|---|---|---|
| Dockhand 1.0.60 | Yes; Git integration, webhooks and auto-sync [S1] | NOT VERIFIED | Yes; schedules [S1] | Yes; Grype and Trivy [S1] | Stack secrets and env; encryption NOT VERIFIED | API routes exist; public API/CLI NOT VERIFIED | Can pull Git stacks; Ansible module NOT VERIFIED | Restic backup, restore, check, prune [S1] |
| Komodo 2.3.4 | Yes; resource sync from Git, sync webhook [S5] | NOT VERIFIED | Yes; auto-update [S5] | NOT VERIFIED | Variables and env; secret handling NOT VERIFIED | Yes; API and CLI [S3][S5] | Strong API/CLI; Periphery deployable by Ansible | Scheduled database backup and restore [S5] |
| Dockge 1.5.0 | No; file-based [S6] | Manual file revert only | Yes [S6] | No documented | Compose env only | No documented | Excellent; plain files on disk | File-level only |
| Arcane 3.3.0 | NOT VERIFIED | NOT VERIFIED | NOT VERIFIED | NOT VERIFIED | NOT VERIFIED | NOT VERIFIED | NOT VERIFIED | NOT VERIFIED |
| Dokploy 0.31.9 | Yes; auto-deploy on push, preview deployments [S10] | Yes [S10] | Auto-deploy; image watch NOT VERIFIED | NOT VERIFIED | Encrypted env; Vault, Infisical, AWS and others [S10] | Yes; REST/OpenAPI, CLI, SDK, MCP [S10] | Strong via API and MCP | Yes; S3 backups including itself [S10] |
| Portainer CE 2.45.5 | GitOps is Business Edition [S12] | NOT VERIFIED | NOT VERIFIED | NOT VERIFIED | NOT VERIFIED | API exists; CE scope NOT VERIFIED | API usable NOT VERIFIED | NOT VERIFIED |
| Compose + Git + Ansible | Yes; Git is the workflow | `git revert` and redeploy | `compose pull` via Ansible | External Trivy or Grype task | Ansible Vault or env files | Yes; Docker CLI and Ansible | Native | Git plus host backup |

## Matrix 3: identity, license and governance

| Candidate | Auth | OIDC / SSO | RBAC | License at pinned version | Commercial restriction | Enterprise-only | Governance |
|---|---|---|---|---|---|---|---|
| Dockhand 1.0.60 | Local users and OIDC [S1] | Yes [S1] | Optional, Enterprise [S1] | BSL 1.1 [S2] | Free personal homelab; paid for organization production; SaaS needs a separate agreement [S2] | RBAC [S1] | Vendor-led: Finsys |
| Komodo 2.3.4 | Local and OIDC [S5] | Yes [S5] | Yes [S5] | GPL-3.0 [S4] | None | None known | Vendor-led: Mogh Tech |
| Dockge 1.5.0 | Local only; no SSO documented [S6] | No documented | No documented | MIT [S7] | None | None | Louis Lam |
| Arcane 3.3.0 | Local; OIDC docs NOT VERIFIED [S8] | NOT VERIFIED | NOT VERIFIED | BSD-3-Clause [S9] | None | None known | Kyle Mendell and community |
| Dokploy 0.31.9 | 2FA and passkeys [S10] | Enterprise only [S10] | Basic roles; custom roles Enterprise [S10] | Apache-2.0 except `/proprietary` under DSAL 1.0 [S11] | Production use of proprietary parts needs an agreement [S11] | SSO, SCIM, custom roles [S10] | Vendor-led: Dokploy Technology Inc. |
| Portainer CE 2.45.5 | Local; exact mode NOT VERIFIED | Business Edition [S12] | Business Edition [S12] | zlib [S13] | CE free, homelab-oriented; BE subscription [S12] | RBAC, GitOps, edge, audit, SSO [S12] | Vendor-led: Portainer.io |
| Compose + Git + Ansible | SSH and OS | OS/PAM, not an app | OS/SSH | N/A for the stack | None | None | Docker and Red Hat communities |

## License statements

- **Dockhand:** "Dockhand is licensed under the Business Source License 1.1
  (BSL 1.1)." Free for a home lab or anything run for yourself and not for a
  business; commercial license for an organization's live systems; each
  version becomes Apache 2.0 four years after publication. [S2]
- **Komodo:** GNU General Public License v3.0. [S4]
- **Dockge:** MIT License. [S7]
- **Arcane:** BSD 3-Clause License, copyright Kyle Mendell. [S9]
- **Dokploy:** Apache License 2.0 for everything outside `/proprietary`;
  `/proprietary` content is under the Dokploy Source Available License
  (DSAL) 1.0, which requires a commercial agreement for production use. [S11]
- **Portainer CE:** zlib license. [S13]

Open source: Komodo, Dockge, Arcane, Portainer CE, Dokploy core.
Source-available: Dockhand, Dokploy's proprietary directories.

## Why Dockhand now

1. It is already the only controller, so keeping it has no migration risk and
   respects the no-two-controllers rule.
2. It covers the features this homelab needs: multi-host and agent mode, OIDC,
   Git deploy with webhooks, Restic backups, image updates and CVE scanning.
3. Personal homelab use is free under BSL 1.1; no license is needed today.
4. Komodo is the strongest open-source alternative, but it adds MongoDB, a Core
   service and a Periphery agent per host. That is a real migration for no
   current capability gap.
5. Compose + Git + Ansible stays authoritative. Dockhand is a UI and operator
   convenience, not the deployment source of truth.

## Adoption plan (keep)

1. Confirm no second controller is running against this host. Done: only
   `managerdocker-dockhand`.
2. Pin the image in its compose file to `fnsys/dockhand:1.0.60` or the running
   image's repo digest
   `sha256:b8aed678af7563680d561db297fe513857c9adc263cc39e373c3434f0d1532e2`
   instead of `latest`, then redeploy.
3. Take a Restic backup of the `managerdocker_data` volume and record the
   restore command next to the compose file.
4. Leave stacks outside `STACKS_DIR` alone. Do not move them just to make them
   appear in the UI; Ansible keeps managing them.
5. Keep the UI on the LAN. Do not enable Enterprise RBAC without a commercial
   license; OIDC is not Enterprise.

## Rollback plan

1. `docker compose down` in `<operator-repo-root>/docker/managerdocker/dockhand`.
   No workload stack depends on it.
2. All stacks keep running; redeploy them with `docker compose up -d` or the
   matching Ansible play if a change is needed.
3. Restore `managerdocker_data` from Restic only if the UI history, schedules or
   Git credentials are needed.
4. The compose files in Git are unchanged by this rollback.

## Re-evaluation triggers

Revisit this decision, and move to Komodo rather than running two controllers,
when any of these becomes true:

- This host starts running an organization's live systems (BSL commercial
  license required).
- RBAC or other Enterprise features are needed.
- The BSL terms, ownership or project health change.
- The fleet grows enough that a Core plus Periphery model is clearly cheaper
  than a single container.

## Open questions

- Dockhand public API/CLI and built-in rollback: NOT VERIFIED.
- Arcane Git deployment, RBAC, backup and vulnerability scanning: NOT VERIFIED.
- Komodo rollback and vulnerability scanning: NOT VERIFIED.
- Portainer CE backup and exact agent/socket modes: NOT VERIFIED.
- Exact footprint of Arcane, Dokploy and Portainer: NOT VERIFIED.

## Sources

- [S1] Dockhand README, `v1.0.60`:
  https://github.com/Finsys/dockhand/blob/v1.0.60/README.md
- [S2] Dockhand LICENSE, `v1.0.60`:
  https://github.com/Finsys/dockhand/blob/v1.0.60/LICENSE.txt
- [S3] Komodo README and compose files, `v2.3.4`:
  https://github.com/moghtech/komodo/tree/v2.3.4
- [S4] Komodo LICENSE, `v2.3.4`:
  https://github.com/moghtech/komodo/blob/v2.3.4/LICENSE
- [S5] Komodo docs at `v2.3.4`: `sync-resources.md`, `backup.md`,
  `permissioning.md`, `auto-update.md`, `advanced.mdx`:
  https://github.com/moghtech/komodo/tree/v2.3.4/docsite/docs
- [S6] Dockge README, `1.5.0`:
  https://github.com/louislam/dockge/blob/1.5.0/README.md
- [S7] Dockge LICENSE, `1.5.0`:
  https://github.com/louislam/dockge/blob/1.5.0/LICENSE
- [S8] Arcane README and compose examples, `v3.3.0`:
  https://github.com/getarcaneapp/arcane/tree/v3.3.0
- [S9] Arcane LICENSE, `v3.3.0`:
  https://github.com/getarcaneapp/arcane/blob/v3.3.0/LICENSE
- [S10] Dokploy README, `v0.31.9`:
  https://github.com/Dokploy/dokploy/blob/v0.31.9/README.md
- [S11] Dokploy LICENSE, LICENSE_PROPRIETARY and TERMS, `v0.31.9`:
  https://github.com/Dokploy/dokploy/tree/v0.31.9
- [S12] Portainer README, `2.45.5`:
  https://github.com/portainer/portainer/blob/2.45.5/README.md
- [S13] Portainer LICENSE, `2.45.5`:
  https://github.com/portainer/portainer/blob/2.45.5/LICENSE
- [S14] Local host inventory, 2026-12-10: `docker ps`, `docker compose ls`,
  `docker inspect managerdocker-dockhand`, and the Dockhand compose file at
  `<operator-repo-root>/docker/managerdocker/dockhand/docker-compose.yaml`.
