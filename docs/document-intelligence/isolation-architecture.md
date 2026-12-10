# Isolation architecture: independent deployments, deployment-level boundary

**Status:** Decided (WF-13, issue #76, operator decision 2026-12-10). **Evidence:** `PASS`
for the WF-04 boundary classification and WF-09 boundary check existing as specifications;
**NOT RUN:** no institutional deployment exists, no isolation test has been executed against
one, and this decision creates none.

## Decision

**Option A is the generic baseline; option B is the required boundary for real institutional
APT workloads.** The generic scaffold supports multiple independent deployments on one host
when appropriate (development, synthetic fixtures, benchmarking). Real institutional data
never runs on the personal homelab: the homelab is the architectural parent, development
environment and benchmark platform - not the institutional processing environment.

Share source code, versioned contracts, reusable plugins, deployment scaffolding and
benchmark methodology. **Never share runtime data or access routes:**

| Asset | Rule |
|---|---|
| Document and media storage | Separate storage roots per deployment; no shared volume carries two boundaries' bytes |
| Databases | Separate PostgreSQL database **and credentials** per deployment (one database per Paperless/backend instance, no shared cluster with cross-tenant access) |
| Processing queues | Separate Redis/broker instance and queues per deployment |
| OCR / inference endpoints | Independent per deployment for institutional workloads. Within the **personal** trust boundary, Paperless, Second Brain and Media Distillation may share compatible local OCR/ASR/embedding/inference services (see Personal ecosystem below) - that sharing never extends across the institutional boundary |
| Vector indexes | Separate indexes per deployment; an institutional deployment's embeddings never enter a personal index |
| Caches and checkpoints | Separate cache/checkpoint namespaces per deployment. WF-07 cache keys are content hashes: **a content hash alone must never grant cross-boundary access or cache reuse** - the namespace is part of the key's scope, and a cross-boundary hit is a defect, not a deduplication win |
| Logs and exports | Separate per deployment; logs are treated as sensitive-content-bearing (prompts and document text leak into logs) |
| Backups | Separate backup sets and restore targets per deployment; restore isolation is tested (section Verification) |
| Secrets and credentials | No credential is valid in two deployments. Rotation in one boundary implies nothing in another |
| Provider accounts / authorisation policies | Per WF-11: no shared credentials across environments; institutional cloud denial is enforced at config, runtime and network level regardless |

## The two deployment shapes

**Generic homelab shape (supported by the scaffold).** Multiple independent Docker Compose
deployments on one host - for example a personal Paperless, a synthetic-fixture APT-shaped
deployment for contract verification, and a benchmark deployment - each with its own instance,
database, Redis, storage, endpoints, cache namespace, indexes, logs, exports, backups, secrets
and access policies. Isolation is by deployment, resource limits and network separation.
**No application-level multi-tenancy is implemented in V0**: there is no shared instance with
tenant rows, and `tenant_boundary_class` (WF-04) remains a manifest classification and a
retrieval-time check (WF-09), never the enforcement mechanism.

**Institutional APT shape (required, not deployed).** APT Paperless operates independently on
an authorised institutional workstation, VM or server, with its own services, database,
storage, backup and egress policy, operable with **no connectivity to the personal Proxmox
infrastructure**. No real institutional document, metadata, embedding, prompt, credential or
backup may be transferred to the personal infrastructure - in either direction, including
"just for testing". The downstream project inherits versioned code, reusable plugins,
deployment scaffolding, contracts and benchmark methodology: never runtime data. Documenting
this profile is in scope now; deploying it, or creating the institutional repository without
verified ownership and authorisation (WF-01), is not.

## Personal ecosystem integration

Within the personal homelab, explicitly authorised integrations may connect Paperless-ngx,
Pi Second Brain and Media Distillation, and they may reuse compatible local OCR, ASR,
embedding and inference services inside that one trust boundary. Loading the same model three
times because three repositories own three apps is waste this decision explicitly avoids.
The sharing is bounded:

- Document ownership, authorisation, provenance, retention and deletion policies remain
  explicit per application (WF-09's boundary check and fencing rules inside the personal
  boundary; WF-07 provenance per document).
- Cross-application integration uses supported APIs and versioned contracts (WF-09 connector,
  WF-04/WF-07/WF-10 contracts), **never direct database access** to another application's
  store.
- A future institutional Second Brain, if one is ever authorised, is a separate deployment
  under the institutional shape above, fully isolated from the personal instance - the
  personal-sharing rule does not extend to it.

## Fail-closed enforcement and verification

Boundary enforcement is fail-closed: missing, ambiguous or mismatched boundary metadata
stops processing and retrieval rather than guessing a side. Negative integration tests -
against synthetic fixtures, in the generic multi-deployment shape on the personal homelab -
must cover, and the future institutional deployment ticket must inherit verbatim:

1. Cross-boundary document retrieval (must return nothing).
2. Unauthorised API access between deployments (must 401/403 and alert, per WF-09).
3. Cache collisions and cross-boundary deduplication attempts (must miss, then namespace-isolate).
4. Queue and storage leakage (a job or file landing in the wrong deployment's roots).
5. Embedding retrieval across indexes.
6. Backup and restore isolation (a personal backup must not be restorable into, or readable
   from, the institutional deployment, and vice versa).
7. Prompt and logging leakage (document text or prompts in a log line that crosses a boundary).
8. Unauthorised provider selection (WF-11: institutional config/runtime/network denial).
9. Institutional network egress (the institutional profile must remain operable and safe with
   egress restricted per WF-11's offline invariant).

Each test states its failing condition in advance; a boundary that has never been observed
to refuse is NOT VERIFIED, however it is configured.

## Alternatives weighed

| Alternative | Verdict | Reason |
|---|---|---|
| C. Single instance, boundary class + permissions separate tenants | Rejected | The ticket's premise: classification is not enforcement. One shared database, cache or queue makes one mistake sufficient to cross, and WF-07's content-hash cache keys would actively serve derived artifacts across the line |
| A. Independent deployments, shared host allowed (generic baseline) | **Adopted for the generic scaffold** | Matches how the homelab actually develops and benchmarks (synthetic fixtures, multiple profiles), at deployment-level cost, with no multi-tenancy platform to build or audit |
| B. Separate hosts, no shared fabric (required for real APT) | **Adopted for institutional workloads** | The personal Proxmox is a home environment with its own exposure and churn; institutional data needs an authorised home, its own backup domain and an egress policy nobody else's convenience can loosen |

## Consequences

- The WF-16 scaffold must be deployment-shaped from the first commit: one Compose deployment =
  one boundary, parameterised by profile - never a multi-tenant service with a tenant switch.
- WF-09's `cross_root_hash_dedup` policy is scoped to one boundary class for exactly this
  reason and must never be widened across deployments.
- The institutional deployment profile is documented (here and in the WF-16 roadmap) so the
  future authorised deployment is a configuration exercise, not a redesign. Creating it
  remains gated on institutional ownership/authorisation (WF-01), untouched by this decision.
- The generic scaffold must remain reusable across deployment shapes - Proxmox homelab,
  plain Linux, Windows/WSL2 (Profile A) and an authorised institutional server - with the
  boundary expressed by deployment shape and profile, never by editing application code.
