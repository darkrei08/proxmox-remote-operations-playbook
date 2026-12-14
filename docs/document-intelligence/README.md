# Document intelligence

Generic, reusable Paperless-based Document Intelligence Stack for the homelab:
architecture decisions, capability baselines, hardware profiles, licensing and the
contracts the downstream projects consume. Decision map: issue #63.

This domain exists because it now has real content, which is the condition
[repository architecture](../repository-architecture.md) sets for a new directory.
One focused document per subject, linked from this README.

| Document | Subject |
|---|---|
| [Ownership and repository hierarchy](ownership-and-repository-hierarchy.md) | Which repository owns which artifact (WF-01, #64) |
| [Paperless capability baseline](paperless-capability-baseline.md) | What Paperless-ngx v3.5.1 does natively, and what it does not (WF-02, #65) |
| [Hardware profiles](hardware-profiles.md) | APT workstation, homelab host and future profiles, with source labels (WF-12, #75) |
| [Licence register](licence-register.md) | Licence verdict per candidate, code and model weights separately (WF-14, #77) |
| [Plugin adoption matrix](plugin-adoption-matrix.md) | Which Paperless plugins to adopt, benchmark, defer or reject, and the single-writer rules (WF-03, #66) |
| [Document ingestion contract](ingestion-contract.md) | The minimal versioned manifest every source must honour, with JSON Schema and examples (WF-04, #67) |
| [#89 ingestion evidence](ingestion-evidence-89.md) | Consolidated byte-identical-originals record for directory, API, and mail-rule paths, with mail retention per WF-08 (V0-2, #89) |
| [Local inference selection](inference-selection.md) | Runtime and model per hardware profile and task, with the evaluation gate (WF-06, #69) |
| [Extraction routing](extraction-routing.md) | The decision ladder from raw bytes to text, routes A-F, and failure states (WF-05, #68) |
| [Provenance standard](provenance-standard.md) | Hash definitions, NT-1 canonicalisation, byte-exact framing, version axes, checkpoints and cache invalidation (WF-07, #70) |
| [Email, PEC, signature and XML ingestion](email-pec-signature-ingestion.md) | Generic mail pipeline, PEC envelope transport, signature verdict model, and the generic/domain split (WF-08, #71) |
| [Second Brain connector contract](second-brain-connector.md) | Paperless-to-Second-Brain hybrid transport, change classes, identity and reconciliation (WF-09, #72) |
| [Downstream consumption](downstream-consumption.md) | How consumers vendor versioned contracts and scaffolds offline, with the drift check (WF-15, #78) |
| [Media Distillation integration](media-distillation-integration.md) | The WF-04 mapping for media, the provisional ASR default and gate, fixed windows with VAD sub-cuts, timestamp citations, and the acquisition rights gate (WF-10, #73) |
| [Cloud provider policy](cloud-provider-policy.md) | Local-first and provider-extensible; cloud disabled in V0 with fail-closed institutional denial (WF-11, #74) |
| [Isolation architecture](isolation-architecture.md) | Independent deployments per boundary; option A generically, option B mandatory for real APT workloads (WF-13, #76) |
| [Roadmap and implementation plan](roadmap-and-implementation-plan.md) | Smallest viable V0 with acceptance gates, V0.1/V0.2, the APT downstream release, and the P1 signature/PEC tickets (WF-16, #79) |

Rules inherited from the map, repeated here because they bind every document in this
directory:

- Local processing is the default. Cloud processing is opt-in, policy-gated and
  tenant-specific (WF-11 decides the gate).
- No institutional document, concrete institutional identifier, personal information or
  credential ever lands in this repository. Synthetic fixtures only.
- A documented upstream capability is not evidence it was run. Labels are `PASS`,
  `NOT RUN`, `BLOCKED` and `NOT VERIFIED`, and a claim with no tag, commit or file
  path is not a claim.
