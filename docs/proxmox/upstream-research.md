# Proxmox upstream research

Comparative index of the upstream repositories named in issue #41: the
ChristianLempa organization set plus Proxmox, homelab and self-hosting
repositories already starred by the user. Each entry records what the project
does, its license and maintenance state, the patterns worth learning from,
whether any part applies to this playbook, overlap with what already exists
here, and an adoption recommendation.

Evidence was collected on 2026-12-09 from the GitHub API: repository metadata,
the default branch's last commit, releases, the LICENSE file, the README and the
top-level tree. This is a documentation-level review, not a code audit. No
upstream code was cloned into this repository.

Verdicts:

- **Adopt** - bring the upstream artifact in as a dependency or direct source.
- **Selective** - reuse specific patterns or files, not the whole project.
- **Reference** - read for ideas and evidence; do not copy.
- **Not applicable** - unrelated to Proxmox operations.
- **Not now** - relevant later, with a named trigger.

None of these repositories is archived (`archived: false` at the evidence date).

## Summary

| Repository | License | Last default-branch commit | Latest release | Verdict |
|---|---|---|---|---|
| [ChristianLempa/homelab](#christianlempahomelab) | MIT | 2026-08-31 | none | Reference |
| [ChristianLempa/boilerplates](#christianlempaboilerplates) | MIT | 2026-08-31 | v0.2.1 | Selective |
| [ChristianLempa/boilerplates-library](#christianlempaboilerplates-library) | MIT | 2026-08-31 | none | Selective |
| [ChristianLempa/cheat-sheets](#christianlempacheat-sheets) | MIT | 2026-08-31 | none | Reference |
| [ChristianLempa/dotfiles](#christianlempadotfiles) | MIT | 2026-11-17 | none | Not applicable |
| [ChristianLempa/dotfiles-win](#christianlempadotfiles-win) | MIT | 2026-08-31 | none | Not applicable |
| [ChristianLempa/proxmox-qdevice](#christianlempaproxmox-qdevice) | MIT | 2026-02-17 | none | Selective |
| [community-scripts/ProxmoxVE](#community-scriptsproxmoxve) | MIT | 2026-12-09 | 2026-12-08 | Reference |
| [MacRimi/ProxMenux](#macrimiproxmenux) | GPL-3.0 | 2026-12-09 | v1.2.9 | Reference |
| [JamesTurland/JimsGarage](#jamesturlandjimsgarage) | none | 2026-11-26 | none | Reference |
| [stevius10/Proxmox-GitOps](#stevius10proxmox-gitops) | MIT | 2026-12-05 | v1.6.1 | Selective |
| [fiveangle/proxmox-dns-ha-autodeploy](#fiveangleproxmox-dns-ha-autodeploy) | none | 2026-11-25 | v1.0.4 | Reference |
| [dockur/proxmox](#dockurproxmox) | MIT | 2026-12-03 | v9.3.1 | Reference |
| [realworldtec/Aoostar-WTR](#realworldtecaoostar-wtr) | MIT | 2026-12-04 | v1.0.1 | Reference |
| [congzhangzh/zfs-on-debian](#congzhangzhzfs-on-debian) | none | 2025-11-02 | none | Reference |
| [Infisical/infisical](#infisicalinfisical) | MIT Expat + `ee/` terms | 2026-12-09 | v0.167.23 | Not now |
| [caronc/apprise](#caroncapprise) | BSD-2-Clause | 2026-12-08 | v2.4.0 | Selective |
| [tailscale/tailcat](#tailscaletailcat) | BSD-3-Clause | 2026-12-03 | v0.8.0 | Not now |
| [jetkvm/kvm](#jetkvmkvm) | GPL-2.0 | 2026-12-09 | release/0.5.11 | Not applicable |
| [opencloud-eu/opencloud-compose](#opencloud-euopencloud-compose) | GPL-3.0 | 2026-12-08 | none | Not applicable |

## ChristianLempa organization set

These are personal documentation and configuration repositories from a
homelab educator. They are useful as a model of how to organize prose and
templates, not as an automation source for this playbook.

### ChristianLempa/homelab

- **URL**: https://github.com/ChristianLempa/homelab
- **Purpose**: the author's entire homelab documentation and configuration set
  for infrastructure, applications, networking and more.
- **License and maintenance**: MIT (LICENSE file: "MIT License"), last
  default-branch commit 2026-08-31, no releases, 2,154 stars, not archived. Slow
  cadence by this playbook's standard (more than 90 days since the last commit).
- **Useful patterns**: one top-level directory per topic or product (`proxmox`,
  `ansible`, `traefik`, `authentik`, `dns`, `longhorn`, `postgres`, ...) with the
  documentation next to the configuration it explains. `proxmox/` is the
  closest analog to `docs/proxmox/` here.
- **Applicable components**: the documentation tree convention and the
  per-service README style; the Ansible directory layout as a comparison point
  for `roles/` and `playbooks/`.
- **Overlap**: high on subject matter (Proxmox, Ansible, homelab operations),
  low on content; it is a personal notes collection, not a tested playbook.
- **Adoption recommendation**: Reference. Do not import the notes: they are
  environment-specific and carry no test evidence.
- **Evidence and limitations**: README, top-level tree and LICENSE read through
  the GitHub API. No directory contents were reviewed in depth.

### ChristianLempa/boilerplates

- **URL**: https://github.com/ChristianLempa/boilerplates
- **Purpose**: the Boilerplates application plus template sets for Docker,
  Kubernetes, Ansible, Terraform and similar stacks; the author's most popular
  repository (8,019 stars).
- **License and maintenance**: MIT, last default-branch commit 2026-08-31,
  latest release v0.2.1 (2026-06-02), not archived.
- **Useful patterns**: templates are real, runnable project skeletons rather
  than snippets; the repository is versioned with releases instead of being a
  rolling collection.
- **Applicable components**: the layout of `templates/` and any future
  `odd/`-style stack scaffolds; release-based versioning of template sets.
- **Overlap**: scaffolding only. It has no Proxmox host or guest automation.
- **Adoption recommendation**: Selective. Borrow the directory layout and
  release discipline; do not add the application as a dependency.
- **Evidence and limitations**: README, tree, metadata and release list. The
  rendered template quality was not evaluated.

### ChristianLempa/boilerplates-library

- **URL**: https://github.com/ChristianLempa/boilerplates-library
- **Purpose**: the template library consumed by the Boilerplates application:
  Docker Compose, Swarm, Kubernetes, Helm, Terraform (Cloudflare, Proxmox,
  NetBird), Ansible, Bash, Python and static-file templates, each with metadata,
  variables and output files.
- **License and maintenance**: MIT, last default-branch commit 2026-08-31 (the
  branch was pushed 2026-12-08), no releases, 202 stars, not archived.
- **Useful patterns**: a template is described by metadata plus declared
  variables plus one or more output files, so a renderer can generate the final
  artifact. Templates are grouped by platform, not by vendor.
- **Applicable components**: the metadata/variables/output-file contract if
  `templates/` ever needs a renderer; the Proxmox Terraform templates as a
  comparison point for guest provisioning.
- **Overlap**: partial with `templates/`; none with the SATA recovery and host
  operations content.
- **Adoption recommendation**: Selective. Reuse the template contract if a
  renderer is introduced; otherwise read only.
- **Evidence and limitations**: README and tree. Individual templates were not
  rendered or tested.

### ChristianLempa/cheat-sheets

- **URL**: https://github.com/ChristianLempa/cheat-sheets
- **Purpose**: the author's personal knowledge base of command references and
  snippets for tools and technologies, organized into `cloud`, `infra`, `linux`,
  `macos`, `misc`, `tools` and `windows`.
- **License and maintenance**: MIT, last default-branch commit 2026-08-31, no
  releases, 4,834 stars, not archived.
- **Useful patterns**: a flat, category-first index that stays browsable as it
  grows; commands are grouped by tool rather than by scenario.
- **Applicable components**: reference material for `docs/` command examples
  (for example Proxmox and Linux command usage). Nothing executable.
- **Overlap**: low. This playbook records verified, ticket-derived procedures,
  not general command references.
- **Adoption recommendation**: Reference only.
- **Evidence and limitations**: README and tree only; no sheet was checked for
  accuracy.

### ChristianLempa/dotfiles

- **URL**: https://github.com/ChristianLempa/dotfiles
- **Purpose**: personal macOS shell and application configuration (`.zsh`,
  `.config`, `.warp`, `.pi`, misc files).
- **License and maintenance**: MIT, last default-branch commit 2026-11-17, no
  releases, 1,180 stars, not archived.
- **Useful patterns**: a single dotfile tree that mirrors `$HOME`, with
  application configs under `.config/`.
- **Applicable components**: none in this repository; workstation setup is
  outside the Proxmox playbook's scope.
- **Overlap**: none.
- **Adoption recommendation**: Not applicable.
- **Evidence and limitations**: README and top-level tree.

### ChristianLempa/dotfiles-win

- **URL**: https://github.com/ChristianLempa/dotfiles-win
- **Purpose**: personal Windows configuration: PowerShell profile, Starship
  prompt, Windows Terminal settings and theme files.
- **License and maintenance**: MIT, last default-branch commit 2026-08-31, no
  releases, 430 stars, not archived.
- **Useful patterns**: none for server operations; it is a desktop
  configuration repository.
- **Applicable components**: none. The Windows guest work here is documented in
  `docs/windows/`, not configured from dotfiles.
- **Overlap**: none.
- **Adoption recommendation**: Not applicable.
- **Evidence and limitations**: README and top-level tree.

### ChristianLempa/proxmox-qdevice

- **URL**: https://github.com/ChristianLempa/proxmox-qdevice
- **Purpose**: a Docker container that runs a Corosync QDevice (external quorum
  device) for Proxmox VE clusters, aimed at two-node clusters and even-numbered
  clusters where a third vote prevents split-brain.
- **License and maintenance**: MIT, last default-branch commit 2026-02-17, no
  releases, 21 stars, not archived. Quiet (about ten months without a commit).
- **Useful patterns**: packaging a quorum helper as a small, host-networked
  compose service with published images; the README explains when a QDevice
  helps and when it does not.
- **Applicable components**: relevant only if this environment ever becomes a
  cluster that needs quorum arbitration. The current work is single-node
  operations and guest provisioning.
- **Overlap**: none today; there is no cluster quorum content in this
  playbook.
- **Adoption recommendation**: Selective, with the trigger "a two-node or
  even-node Proxmox cluster is introduced". Re-evaluate the image at that point
  instead of deploying an unmaintained one.
- **Evidence and limitations**: README, compose/Dockerfile tree, metadata. The
  container was not built or tested.

## Starred Proxmox and homelab repositories

### community-scripts/ProxmoxVE

- **URL**: https://github.com/community-scripts/ProxmoxVE
- **Purpose**: the community continuation of the tteck helper scripts: a large
  catalogue of install and update scripts that create LXC containers and VMs
  for self-hosted applications on Proxmox VE.
- **License and maintenance**: MIT (LICENSE: "MIT License", copyright
  "2021-2026 tteck | community-scripts ORG"), last default-branch commit
  2026-12-09, latest release tagged 2026-12-08 (date-based releases), 30,287
  stars, not archived. Very active.
- **Useful patterns**: a consistent script shape per application (environment
  checks, container creation, install, update path), shared helper libraries,
  and a generated application catalogue. The update scripts keep existing
  guests current.
- **Applicable components**: `scripts/` conventions for guest creation, and
  the catalogue/README generation idea for `docs/`. The compatibility-matrix
  approach in `docs/proxmox/compatibility-matrix.md` is the local counterpart.
- **Overlap**: high on LXC provisioning; low on host-level storage and SATA
  work. It installs applications; this playbook documents host and guest
  operations with evidence.
- **Adoption recommendation**: Reference. Do not vendor the catalogue: it is a
  different product with its own support model and would swamp this repository.
  Call it from a documented procedure only if a specific application install is
  ever needed.
- **Evidence and limitations**: README, top-level tree, LICENSE, metadata and
  release list. Script internals were not reviewed.

### MacRimi/ProxMenux

- **URL**: https://github.com/MacRimi/ProxMenux
- **Purpose**: an interactive management and utility toolkit for Proxmox VE
  (menus, post-install tuning, hardware and VM helpers).
- **License and maintenance**: GPL-3.0, last default-branch commit 2026-12-09,
  latest release v1.2.9 (2026-11-30), 3,384 stars, not archived. Very active.
- **Useful patterns**: menu-driven discovery of host state, and a clean split
  between interactive menus and underlying scripts.
- **Applicable components**: read-only host audit menus as a model for the
  "inspect, then propose" style already used in
  `docs/proxmox/host-optimization-audit.md` and
  `docs/proxmox/benchmark-plan.md`.
- **Overlap**: partial: host tuning and management. Its changes are
  imperative and menu-driven; this playbook requires evidence, rollback values
  and an approved unit per change.
- **Adoption recommendation**: Reference. GPL-3.0 code must not be copied into
  this repository without changing its licensing, so keep it out of `scripts/`
  and `roles/`.
- **Evidence and limitations**: README, tree, LICENSE, metadata. No script was
  executed.

### JamesTurland/JimsGarage

- **URL**: https://github.com/JamesTurland/JimsGarage
- **Purpose**: a large collection of Docker Compose files and configuration for
  self-hosted applications, organized per application and used in the author's
  videos (Proxmox, Docker Swarm, Kubernetes, LXC and related topics).
- **License and maintenance**: no LICENSE file and no license metadata, so the
  default "all rights reserved" applies. Last default-branch commit 2026-11-26,
  no releases, 4,727 stars, not archived.
- **Useful patterns**: one directory per application with a runnable compose
  file; a practical breadth-first catalogue. The `.gitleaks.toml`,
  `.pre-commit-config.yaml` and `.yamllint.yaml` show a useful hygiene setup for
  a config-only repository.
- **Applicable components**: compose file style for `compose.yaml`-based
  services, and the linting/secret-scanning config as a pattern for `tests/`
  checks.
- **Overlap**: partial: Docker Compose services on Proxmox guests, not host or
  guest lifecycle automation.
- **Adoption recommendation**: Reference only. Without a license, no code or
  configuration can be copied into this repository. Reimplement ideas
  independently.
- **Evidence and limitations**: README, top-level tree, LICENSE check. No
  compose file was validated.

### stevius10/Proxmox-GitOps

- **URL**: https://github.com/stevius10/Proxmox-GitOps
- **Purpose**: a self-contained GitOps environment for provisioning and
  orchestrating Linux containers (LXC) on Proxmox VE: an extensible
  monorepository resolved from Git submodules at runtime, providing an IaC
  abstraction for container-based infrastructure.
- **License and maintenance**: MIT, last default-branch commit 2026-12-05,
  latest release v1.6.1 (2026-12-05), 659 stars, not archived. Active.
- **Useful patterns**: declarative container definitions, a lifecycle pipeline,
  base/config/local layering (`base`, `config`, `local`, `globals.json`,
  `globals.stage.json`), and an explicit architecture/trade-offs section in the
  README. The `container.env` and `tasks/` split separates data from actions.
- **Applicable components**: `roles/` and `playbooks/` can borrow the
  layered-variables idea and the "declare a guest, then reconcile" model. The
  lifecycle and self-containment concepts are relevant to any future
  provisioning role in `odd/`.
- **Overlap**: high on intent (LXC provisioning and orchestration), different on
  mechanism (Git submodules plus its own pipeline versus Ansible roles here).
  Its scope is guest lifecycle; this playbook also covers host storage,
  SATA link recovery and access.
- **Adoption recommendation**: Selective. Read the architecture and lifecycle
  design; do not import the monorepo/submodule model. Reuse only the
  configuration layering and reconciliation vocabulary.
- **Evidence and limitations**: README (including its architecture and
  trade-offs sections) and tree were read. The pipeline itself was not executed
  or audited.

### fiveangle/proxmox-dns-ha-autodeploy

- **URL**: https://github.com/fiveangle/proxmox-dns-ha-autodeploy
- **Purpose**: one command that turns an empty Proxmox host into a redundant,
  tested Technitium DNS pair: two Debian 13 LXCs (up to four nodes), Docker,
  a keepalived floating VIP, zone sync, and a live failover test. It can place
  the secondary on a separate non-clustered Proxmox host over SSH.
- **License and maintenance**: no LICENSE file and no license metadata. Last
  default-branch commit 2026-11-25, latest release v1.0.4 (2026-11-25),
  10 stars, not archived.
- **Useful patterns**: deployment that ends in verification (including a real
  failover test), an interactive questionnaire with defaults plus an unattended
  answers file, per-host storage/network choices, snapshots before upgrades,
  and automatic rollback when a node is unhealthy. The zero-downtime VIP
  handover during upgrades is a good example of turning an operational risk
  into a tested step.
- **Applicable components**: the "deploy, then prove it" acceptance style for
  `docs/proxmox/compatibility-matrix.md` and the test procedures in `tests/`;
  the questionnaire-plus-answers-file pattern for any future deployment script.
- **Overlap**: partial: LXC creation and guest services. It is narrow (DNS HA)
  where this playbook is broad (host operations and recovery).
- **Adoption recommendation**: Reference. No license means no code reuse. The
  verification and rollback ideas can be reimplemented independently.
- **Evidence and limitations**: README and tree only. The deploy script was not
  run; its claims (three-second failover, zero-second failback) are the
  author's measurements.

### dockur/proxmox

- **URL**: https://github.com/dockur/proxmox
- **Purpose**: runs a full Proxmox VE node inside a Docker container, with the
  familiar web interface, for experimentation without dedicated hardware.
- **License and maintenance**: MIT, last default-branch commit 2026-12-03,
  latest release v9.3.1 (2026-11-26), 345 stars, not archived.
- **Useful patterns**: disposable, reproducible Proxmox environments for testing
  UI or API behavior before touching a real host.
- **Applicable components**: useful for `tests/` if a nested Proxmox instance is
  ever needed to validate a script without the real node. Not needed for
  read-only documentation work.
- **Overlap**: none with production operations; potential overlap with the test
  matrix.
- **Adoption recommendation**: Reference, with the trigger "a test needs a real
  Proxmox API/UI but no hardware".
- **Evidence and limitations**: README and metadata. Nested virtualization
  requirements were not tested on this host.

### realworldtec/Aoostar-WTR

- **URL**: https://github.com/realworldtec/Aoostar-WTR
- **Purpose**: field-tested fixes for running large Seagate drives in AOOSTAR
  WTR MAX, WTR PRO and R7 NAS boxes under TrueNAS SCALE: cold-boot inrush
  current (drive spin-up setting), SATA link power management (LPM) errors, and
  drive burn-in.
- **License and maintenance**: MIT, last default-branch commit 2026-12-04,
  latest release v1.0.1 (2026-12-04), 1 star at the evidence date, not archived.
  New and small, so treat its findings as one team's measurements.
- **Useful patterns**: the SATA LPM section is directly relevant to the `ata3`
  1.5 Gbps downshift. It documents that LPM transitions on a marginal link
  produce UDMA CRC errors and speed fallback, and shows how to make
  `ahci.mobile_lpm_policy=1` persistent on TrueNAS with two layers. The
  inrush-current document is a good example of measuring at the wall and tying
  a symptom (POST hang) to a power budget.
- **Applicable components**: evidence for `docs/proxmox/sata-link-recovery-plan.md`
  and `docs/proxmox/ata3-monitoring-evidence.md`; the LPM kernel parameter as a
  candidate to test on the storage host. Its hardware is AOOSTAR, which matches
  the WTR Pro node referenced in this repository.
- **Overlap**: high on the SATA link problem, different OS (TrueNAS versus
  Proxmox/Debian).
- **Adoption recommendation**: Reference. Cite the LPM finding as corroborating
  evidence; do not copy its scripts, and verify any kernel parameter on this
  host before applying it.
- **Evidence and limitations**: README only. The measurements were not
  reproduced here.

### congzhangzh/zfs-on-debian

- **URL**: https://github.com/congzhangzh/zfs-on-debian
- **Purpose**: scripts to install Debian with a ZFS root filesystem on VPS
  providers, with provider auto-detection (Hetzner, Netcup, generic), LZ4
  compression and simplified ZFS layout.
- **License and maintenance**: no LICENSE file and no license metadata. Last
  default-branch commit 2025-11-02, no releases, 16 stars, not archived. Quiet
  (over a year without a commit).
- **Useful patterns**: provider detection before destructive disk work, and a
  deliberately reduced ZFS dataset count.
- **Applicable components**: only if a guest or host needs a ZFS-root Debian
  install. The storage content here (`docs/proxmox/retention-plan.md`,
  thin-pool planning) is adjacent but concerns Proxmox storage, not root-on-ZFS
  installers.
- **Overlap**: low.
- **Adoption recommendation**: Reference only; no license and little
  maintenance. Prefer the distribution's documented ZFS installation path.
- **Evidence and limitations**: README and metadata only. The scripts were not
  inspected.

## Starred infrastructure and service repositories

### Infisical/infisical

- **URL**: https://github.com/Infisical/infisical
- **Purpose**: an open-source security infrastructure platform for secrets,
  certificates, keys, privileged access and AI-agent access, with a backend,
  frontend, Helm charts and Docker deployment files.
- **License and maintenance**: the LICENSE grants MIT Expat terms to content
  outside `ee/`, while `ee/` carries its own license (GitHub reports
  `NOASSERTION`). Last default-branch commit 2026-12-09, latest release
  v0.167.23 (2026-12-04), 33,513 stars, not archived. Very active.
- **Useful patterns**: configuration through `.env` examples per environment,
  a standalone Dockerfile plus Helm charts, and a documented self-hosting path.
- **Applicable components**: a candidate secrets backend for `roles/` if this
  playbook ever needs one; today it does not, and secrets stay outside Git by
  rule (`docs/proxmox/README.md`).
- **Overlap**: none with the current content; potential overlap with credential
  handling for automation.
- **Adoption recommendation**: Not now. Trigger: "the playbook needs a shared
  secrets store for automated runs". Evaluate the `ee/` licensing split before
  adopting.
- **Evidence and limitations**: README, LICENSE, tree and metadata. Self-hosting
  was not attempted.

### caronc/apprise

- **URL**: https://github.com/caronc/apprise
- **Purpose**: one notification library and CLI that sends to almost every
  popular notification service (Telegram, Discord, Slack, Gotify, ...), with
  tags for grouping targets.
- **License and maintenance**: BSD-2-Clause, last default-branch commit
  2026-12-08, latest release v2.4.0 (2026-12-06), 18,011 stars, not archived.
  Very active.
- **Useful patterns**: a single URL-style syntax per service, asynchronous
  sends, and tag-based fan-out. Easy to embed as a library or call as a CLI.
- **Applicable components**: a notification step for long-running `scripts/`
  or `playbooks/` (for example, alerting when a SATA recovery run finishes). No
  current script sends notifications.
- **Overlap**: none today.
- **Adoption recommendation**: Selective, with the trigger "an automation needs
  to report an outcome beyond stdout". BSD-2 is compatible with this
  repository's use.
- **Evidence and limitations**: README, LICENSE and metadata only. Not
  installed or tested.

### tailscale/tailcat

- **URL**: https://github.com/tailscale/tailcat
- **Purpose**: netcat over Tailscale's data plane without its control plane:
  point-to-point WireGuard-encrypted tunnels with DERP for NAT traversal,
  exchanging connection metadata out of band.
- **License and maintenance**: BSD-3-Clause, last default-branch commit
  2026-12-03, latest release v0.8.0 (2026-11-23), 12,386 stars, not archived.
  Active but pre-1.0.
- **Useful patterns**: a clean Go library/CLI split under `cmd/tailcat`, and
  out-of-band connection bootstrapping.
- **Applicable components**: none required. Access here is SSH through the
  documented matrix in `docs/proxmox/access.md`, not a mesh VPN.
- **Overlap**: none; it is a connectivity tool.
- **Adoption recommendation**: Not now. Trigger: "direct SSH is unavailable and
  a relay path is needed". Pre-1.0 API is a reason to wait.
- **Evidence and limitations**: README, tree and metadata. Not run.

### jetkvm/kvm

- **URL**: https://github.com/jetkvm/kvm
- **Purpose**: the JetKVM device firmware and web UI: a Go service for a hardware KVM with video, USB HID, virtual media, WebRTC, MQTT and Tailscale support.
- **License and maintenance**: GPL-2.0, last default-branch commit 2026-12-09,
  latest release `release/0.5.11` (2026-12-04), 5,523 stars, not archived. Very
  active.
- **Useful patterns**: none that transfer to Proxmox host operations; it is
  embedded device firmware around specific hardware.
- **Applicable components**: none. It is a physical access device, not software
  this playbook runs.
- **Overlap**: none.
- **Adoption recommendation**: Not applicable.
- **Evidence and limitations**: README, tree and metadata.

### opencloud-eu/opencloud-compose

- **URL**: https://github.com/opencloud-eu/opencloud-compose
- **Purpose**: Docker Compose configurations for deploying OpenCloud (file
  sync/share) in different environments: Traefik or external proxy, Collabora
  or Euro Office, Keycloak/LDAP, Tika search, monitoring, Radicale.
- **License and maintenance**: GPL-3.0, last default-branch commit 2026-12-08,
  no releases, 492 stars, not archived. Active.
- **Useful patterns**: modular compose overlays per option, and an explicit
  warning to use the official docs for production.
- **Applicable components**: none for Proxmox host operations. It is a service
  deployed on a guest, not part of this playbook.
- **Overlap**: none.
- **Adoption recommendation**: Not applicable.
- **Evidence and limitations**: README, tree and metadata.

## Takeaways

1. The Proxmox-specific upstreams split into two groups: guest/app provisioning
   catalogues (`community-scripts/ProxmoxVE`, `ProxMenux`, `JimsGarage`) and
   opinionated guest lifecycle systems (`Proxmox-GitOps`, `proxmox-dns-ha-autodeploy`).
   None covers this playbook's host-storage and SATA recovery ground.
2. The most transferable ideas are process patterns, not code: declarative
   guest definitions with layered variables (Proxmox-GitOps), deploy-then-verify
   with rollback (fiveangle), template metadata contracts (boilerplates-library)
   and a topic-per-directory documentation tree (ChristianLempa/homelab).
3. Licensing narrows the field: JimsGarage, fiveangle, zfs-on-debian have no
   license, and ProxMenux and opencloud-compose are GPL. Only ideas may be taken
   from those; MIT-licensed projects (Proxmox-GitOps, dockur/proxmox,
   Aoostar-WTR) are safe to reuse with attribution.
4. `realworldtec/Aoostar-WTR` is the only starred repository that directly
   corroborates the `ata3` SATA link symptoms, and its hardware family matches
   the WTR Pro node here.
