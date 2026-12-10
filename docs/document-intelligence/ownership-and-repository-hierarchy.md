# Document Intelligence Stack: ownership and repository hierarchy

**Status:** Decided (map #63, WF-01 / issue #64, operator decision 2026-12-10).
**Evidence:** `PASS` for the decision itself. Nothing in this document is implemented by
recording it; implementation state is recorded per ticket with file, commit or tag evidence.

## Question

Which repository owns which artifact, and what exactly does "the homelab repository is the
parent" mean when the downstream projects stay independent?

## Decision

### 1. This repository is the generic parent

`darkrei08/proxmox-remote-operations-playbook` is the canonical infrastructural and
architectural parent. It owns the generic, reusable Document Intelligence Stack:

- Paperless-ngx deployment scaffolding.
- Generic plugins and reusable adapters.
- OCR, document parsing and local inference architecture.
- Hardware-aware deployment profiles.
- Generic email and document ingestion.
- Security, backup and recovery for the stack.
- Benchmark methodology and reproducible configurations.
- Versioned integration contracts.
- Architectural decisions and upstream research.

Rules that make this enforceable rather than aspirational:

- Placement follows [repository architecture](../repository-architecture.md): a conditional
  directory such as `stacks/<name>/` is created only with its first real content, and this
  documentation domain is created by this decision because it now has content.
- The repository is not renamed by this decision, and no monorepo is introduced. The
  rename to `homelab` stays tracked in issue #50.
- The generic parent never contains APT-specific administrative rules, real documents,
  personal information or credentials. Synthetic fixtures and sanitized schemas only.
- Paperless-ngx is not forked unless a documented upstream limitation makes it unavoidable
  (map #63 rule; the limitation has to be named in the ticket that proposes the fork).

### 2. `apt-paperless-ngx` is a separate, autonomous downstream project

It consumes the generic architecture and approved contracts from this repository and owns
everything institutional:

- PEC, SUAP, SCIA and administrative documents.
- SIST, CIN, CIR and accommodation matching.
- Administrative classification and dossier reconstruction.
- Compliance, institutional access policies and reporting.
- Its own deployment configuration and release lifecycle.

Institutional content never reaches the personal homelab, the personal Second Brain or a
remote AI provider. No repository is created for it under the operator's personal GitHub
account yet: repository ownership and institutional authorization are a separate decision,
and they do not block generic architectural research under map #63.

### 3. Second Brain and Media Distillation stay independent consumers

| Project | Owns | Consumes from the parent |
|---|---|---|
| `pi-second-brain-stack` | Design and reference configuration of the knowledge stack | Approved contracts and profiles |
| `pi-second-brain-backend` | Knowledge ingestion, segmentation, embeddings, retrieval, RAG, memory, citations | Paperless connector contract (WF-09) |
| `pi-second-brain-shell` | Open WebUI plugins for the pinned shell image | Nothing directly; it talks to the backend |
| `media-distillation-toolkit` | Audiovisual ingestion, ASR, frame extraction, transcript processing, timestamp provenance | Ingestion contract (WF-04) and hash/checkpoint standard (WF-07), via WF-10 |

None of them owns the generic Paperless stack. The connector implementation lives in the
Second Brain repositories, not here; the toolkit's domain logic does not move here.

No new shared-core repository is created until at least two concrete integrations
demonstrate that extracting common code is justified. Record the two integrations by name
in the ticket that proposes the extraction.

### 4. Ownership table for the deliverables

| Deliverable (map #63, Phase 10) | Owning repository |
|---|---|
| Wayfinder decision map and decision records | This repository |
| Upstream research inventory and starred-repository audit | This repository (research), `github-starred-portfolio` (the star inventory itself) |
| Generic Document Intelligence architecture | This repository |
| Paperless-ngx scaffold specification | This repository (`stacks/paperless-ngx/` when built) |
| Generic plugins and reusable adapters | This repository (`stacks/paperless-ngx/` plugins, or a thin adapter beside it) |
| Generic email and document ingestion | This repository (specification and scaffold); the APT project implements its own PEC/administrative ingestion |
| Stack security, backup and recovery procedures | This repository (generic procedures); each deployment owns its instance and its backups |
| Plugin compatibility matrix | This repository |
| OCR and inference benchmark plan and results | This repository |
| Hardware profiles | This repository |
| Content-processing and provenance contracts | This repository (schema); consumers validate locally (WF-15) |
| Security and isolation architecture | This repository for the generic rules (security and backup/recovery procedures above); each deployment owns its instance |
| Google Workspace and cloud-provider evaluation | This repository |
| Downstream APT project requirements | This repository for the generic split; requirements text moves to `apt-paperless-ngx` when it exists |
| Second Brain connector specification | This repository (specification); implementation in `pi-second-brain-backend` |
| Media Distillation integration specification | This repository (specification); implementation in `media-distillation-toolkit` |
| Cross-repository dependency and ownership map | This repository |
| Prioritized implementation tickets | This repository, once their decisions are resolved (WF-16) |
| Release and migration strategy | This repository for the generic stack; each downstream project for its own releases |

### 5. What this repository will never contain

- Institutional (APT) documents, real administrative records, and concrete identifiers
  from them (document numbers, personal data, credentials). Naming the institutional
  *systems* a downstream project must handle (section 2) is architecture, not an
  identifier; an identifier is a value that singles out a real record or person.
- A copy of Second Brain's gateway or retrieval runtime.
- Media Distillation's application logic.
- A second star catalog: the inventory stays in `github-starred-portfolio` and is refreshed
  there (Phase 2 finding: the snapshot has no `archived`, `license` or `pushed_at` fields, so
  it is discovery evidence, not lifecycle evidence).

## Alternatives weighed

| Alternative | Verdict | Reason |
|---|---|---|
| Homelab parent owns the generic stack, downstream projects consume contracts | **Chosen** | Matches the operator decision and the existing domain-first layout; keeps institutional rules out of a public repository |
| One monorepo for all four projects | Rejected | Collapses the isolation boundary and the separate release lifecycles the map requires |
| A new shared-core repository now | Rejected for now | No concrete integration has yet proven common code; revisit after two named integrations (section 3) |
| Paperless owned by Second Brain or by the APT project | Rejected | Both are consumers with narrower scope; the operator requires Paperless as a first-class homelab stack |
| Create `apt-paperless-ngx` under the personal account now | Deferred | Ownership and institutional authorization are unresolved; noting the blocked decision does not block generic research |

## Consequences

- WF-04, WF-07 and WF-15 (contracts and consumption) can be decided without waiting for the
  APT repository to exist.
- WF-09's connector is specified here and implemented in `pi-second-brain-backend`.
- Any proposal that needs a new repository, a fork, or an institutional identifier must
  cite this document and name the unresolved authorization explicitly.
