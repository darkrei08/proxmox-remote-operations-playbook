# Software adoption and licensing policy

This is the source of truth for choosing and recording software in the Proxmox
homelab. It defines the vocabulary, the pre-adoption checklist, and the register
format. It is a policy, not legal advice: a license question with money,
distribution, or customer consequences goes to a lawyer.

It applies to the hypervisor, guest images, containers, CLIs, Ansible
collections and roles, backup and monitoring agents, web UIs, and hosted
services the homelab depends on. It does not authorize any host change; each
install or upgrade still needs its own approved unit.

## 1. Vocabulary

Use [SPDX identifiers](https://spdx.org/licenses/). "Open source" means
OSI-approved, nothing looser.

| Class | Examples (SPDX) | Default treatment |
|---|---|---|
| OSI-approved open source | `MIT`, `BSD-2-Clause`, `BSD-3-Clause`, `Apache-2.0`, `MPL-2.0`, `CDDL-1.0`, `EPL-2.0`, `LGPL-2.1-only`, `LGPL-3.0-or-later`, `GPL-2.0-only`, `GPL-3.0-or-later`, `AGPL-3.0-or-later` | Preferred. Record it; no extra approval. |
| Source-available, not OSI-approved | `BUSL-1.1`, `SSPL-1.0`, `Elastic-2.0`, `RSALv2`, PolyForm licenses | Needs a decision record and an exit plan. |
| Freeware or proprietary | Vendor appliance, closed-source CLI, no-cost hosted service | Needs a decision record, a data-export path, and an exit plan. |
| Commercial subscription | Support subscription, enterprise edition, license key | Needs budget approval, a key-handling note, and the edition recorded. |
| Content licenses | `CC0-1.0`, `CC-BY-4.0` | Allowed for documentation; keep attribution. |

A project can change class between releases. The register therefore pins a
version and records the license at that version, not the project's current
website.

## 2. Before adoption

Record all ten answers. `unknown` is an allowed answer, but it blocks adoption.

1. **Artifact identity.** Product, component, exact version, tag or commit, and
   container image digest. A floating tag is not an identity.
2. **License at that artifact.** Read `LICENSE`, `COPYING`, `NOTICE`, the
   package copyright, or the image label at the pinned version. Do not infer it
   from the project page.
3. **SPDX and OSI status.** Record the identifier and whether OSI approved it.
   If the project does not say `only` or `or-later`, record the ambiguity
   instead of guessing.
4. **License history.** On the upstream repository:
   `git log --follow -- LICENSE`. A past relicensing is a future-risk signal,
   not automatically a rejection.
5. **Governance.** Foundation or community project, or a single vendor? DCO or
   a CLA? A CLA that lets one company relicense the project is a risk factor.
6. **Open-core boundary.** What the free edition includes, what needs a paid
   key, and what stops working when the key expires.
7. **Data portability.** Documented export, open formats, and a standard API.
   Prefer S3, HTTP, SQL, or plain files to a proprietary store.
8. **Maintenance.** Last release, cadence, security advisories, whether
   binaries or only source are published, and whether the edition is
   supported.
9. **Decision and conditions.** `adopted`, `conditional`, `hold`, or
   `rejected`, with conditions and an exit plan.
10. **Register entry.** Write it below and link the evidence.

## 3. Rules

- Pin versions. An upgrade that crosses a license change is a new decision,
  not a routine update.
- A new release is a new artifact. The license at the old tag does not cover
  the new one; re-read it before upgrading.
- OSI-approved is necessary, not sufficient. A project can be AGPL and still
  stop being maintained.
- Record the edition, not just the product: community, enterprise, hosted, or
  trial. A paid edition is not the free one.
- Prefer portable data. An exit plan that depends on the vendor's own export
  tool is a weak exit plan.
- Keep license texts and notices with anything you distribute, and do not strip
  copyright headers from modified source.
- Copyleft is normal in a homelab. Internal use is not distribution, but
  offering a modified AGPL service to network users carries source-offer
  obligations. Ask before modifying and exposing one.
- Re-review every register entry annually, and immediately on a major version,
  a license change, or an edition change.

## 4. Register

### 4.1 Format

One YAML entry per component. A component is the smallest thing with its own
license: `pve-manager` and `zfsutils-linux` are separate entries even though
both come from the same Proxmox VE install.

```yaml
- id: pve-manager
  product: Proxmox VE
  component: pve-manager
  role: virtualization host
  version: "9.3.1"
  commit: null
  image_digest: null
  license_spdx: AGPL-3.0-or-later
  osi_approved: true
  license_evidence:
    - kind: package-copyright
      location: /usr/share/doc/pve-manager/copyright
      pinned_to: "pve-manager 9.3.1"
  source_url: https://git.proxmox.com/?p=mirror/pve-manager.git
  governance: single vendor (Proxmox Server Solutions GmbH)
  edition: community
  decision: adopted
  decision_date: 2026-12-09
  owner: homelab operator
  conditions: []
  exit_plan: none required for the hypervisor; guest backups stay restorable off-host.
  review_after: 2027-12-09
```

Field rules:

- `version` is exact. Use `commit` for source-only adoption and
  `image_digest` for containers; leave the others `null`.
- `license_evidence` points at the pinned artifact, not the project home page.
  Host paths are read-only evidence and never contain secrets.
- `decision` is one of `adopted`, `conditional`, `hold`, or `rejected`.
- `conditions` lists what must happen before the next upgrade.
- `exit_plan` is required for every non-OSI license, every single-vendor
  edition, and every hosted service.
- `review_after` is at most one year out.

### 4.2 Current entries

Verified read-only on 2026-12-09. No package was installed, upgraded, or
removed on the host.

| id | Component | Pinned version | SPDX | OSI | Evidence | Decision |
|---|---|---|---|---|---|---|
| `pve-manager` | Proxmox VE `pve-manager` | `9.3.1` | `AGPL-3.0-or-later` | yes | Host `/usr/share/doc/pve-manager/copyright` (`License: AGPL-3+`) | adopted |
| `openzfs` | OpenZFS `zfsutils-linux` | `2.4.4-pve1` | `CDDL-1.0` | yes | Host `/usr/share/doc/zfsutils-linux/copyright` | adopted |
| `ansible-core` | Ansible | not pinned | `GPL-3.0-or-later` | yes | `ansible/ansible` `v2.19.9` `COPYING`; README "GNU General Public License v3.0 or later" | conditional |
| `community.proxmox` | Ansible collection | `2.1.0` | `GPL-3.0-or-later` | yes | Tag `2.1.0`: `COPYING`, `LICENSES/GPL-3.0-or-later.txt`, `REUSE.toml` | adopted |
| `minio` | MinIO Object Store | `RELEASE.2025-10-15T17-29-55Z` | `AGPL-3.0` | yes | Tag `LICENSE` and `README.md` ("AGPL v3") | hold |

Notes:

- `proxmox-ve` is a `9.3.0` metapackage; the licensed code of record is
  `pve-manager`.
- `ansible-core` is conditional: `requirements.yml` pins only
  `community.proxmox`. Record the runtime version before the next scaffold
  change.
- `minio` is a worked example, not an adopted component of this repository.
  See section 5.

## 5. Case study: MinIO

MinIO is the reference case for why the register records more than SPDX. All
evidence below was read at the named tag or URL.

| Artifact or date | What the evidence shows |
|---|---|
| 2015 tag `release-1434511043` | `LICENSE` is Apache-2.0. |
| 2021-04-23, commit `069432566fcf` | `LICENSE` replaced; commit message "update license change for MinIO". AGPL-3.0 from here. |
| `RELEASE.2024-01-16T16-07-38Z` | `LICENSE` is AGPL-3.0. |
| `RELEASE.2025-04-22T22-12-26Z` | `LICENSE` is AGPL-3.0. |
| `RELEASE.2025-10-15T17-29-55Z` | `LICENSE` is AGPL-3.0; `README.md` says "AGPL v3". |
| [AIStor announcement](https://www.min.io/blog/aistor-overview), 2025 | Two binaries: MinIO Object Store stays AGPLv3; AIStor carries a commercial license. |
| [Pricing page](https://www.min.io/pricing), accessed 2026-12-09 | The original AGPL edition is "no longer maintained": codebase frozen, no new features, bug fixes, or security patches. AIStor is the supported product. |

What the policy takes from it:

1. **An OSI license does not guarantee maintenance.** Record maintenance
   separately from license.
2. **The license did not change in 2025; the product split did.** A register
   that records only SPDX would miss the change that matters.
3. **Pin and keep the license text.** The website can change faster than a tag.
4. **Keep the data portable.** Object data with S3 semantics can move;
   proprietary metadata, IAM, and console state may not.
5. **Test an exit before you need it.** Export and restore one bucket on
   another S3-compatible implementation.

## 6. Open items

- Pin `ansible-core`, or record the runtime version actually used, before the
  next scaffold change.
- If MinIO is in use on the homelab, replace it or record a pinned,
  unmaintained-version exception with an exit date.
- Add guest OS images and the remote-access client to the register when they
  are next touched; their licenses are not recorded here yet.

## 7. Evidence limits

- Verified read-only on 2026-12-09: host package copyright files, upstream
  `LICENSE`/`COPYING` at the pinned tags, and the MinIO pages cited above.
- OSI status is taken from the SPDX/OSI license lists; no legal review was
  performed.
- No Proxmox host change was made for this document.
