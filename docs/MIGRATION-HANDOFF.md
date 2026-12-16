# Migration handoff (2026-12-16)

Emergency consolidation of this repository before the current development server is
retired. This document and [RECOVERY-MANIFEST.json](RECOVERY-MANIFEST.json) are the
durable, repository-owned record; nothing here depends on the old machine surviving.

## 1. Repository and remote

| Item | Value |
|---|---|
| Repository | `darkrei08/proxmox-remote-operations-playbook` (public) |
| Remote | `https://github.com/darkrei08/proxmox-remote-operations-playbook.git` |
| Integration branch | `dev` |
| Release branch | `main` (not modified by this consolidation) |
| `dev` baseline before consolidation | `ebadf762fbdc6f9529b1656fc3fc0dbab20dc337` |
| Consolidation branch | `prestaged/dev-20261216-152240` (merged into `dev` by PR #302) |
| `dev` after the consolidation merge | `4d435ffd93b588cb3b3df368e9878bd935b00e87` (merge commit of PR #302; GitHub Actions `checks` PASS) |
| `dev` after the handoff PRs (#303, #304) | `752b36a0b9513a0de35d0b2fd1330f781783931f` (merge commit of PR #304; GitHub Actions `checks` PASS) |
| Issue tracker | GitHub Issues (`gh` CLI), conventions in [docs/agents/issue-tracker.md](agents/issue-tracker.md) |
| Wayfinder maps | #255 (File Manager), #63 (Document Intelligence), #38 (Homelab evolution), #19 (Proxmox host optimization), #6 (OPNsense / VLAN) |

The consolidation merge is `4d435ffd93b588cb3b3df368e9878bd935b00e87` on `dev`; PR #303
recorded it, PR #304 restored the recovered IPv6 note, and this update records both.
`git log -1 dev` names the current `dev` tip; the newest commit touching this file is
the last handoff commit.

## 2. What the consolidation merged

Recovered and integrated work (all originally on local topic branches, all still
present on the remote unchanged):

| Source branch | Tip SHA | Outcome |
|---|---|---|
| `docs/36-goal-reconciliation` | `1a52ca37bdcbd42a06055a96a55bb052cf3fdbb0` | Merged: native JSON PBS read-back, exact-once verify-job match, `tests/pbs-readback/` fixture harness |
| `research/dhcp-dns-ownership` | `4001d50` | Merged: research note, relocated to `docs/proxmox/dhcp-dns-ownership.md` |
| `research/easy-bridge-dx3301-t1` | `7fd91ee` | Merged: research note, relocated to `docs/proxmox/zyxel-dx3301-t1-easy-bridge.md` (vendor factory LAN addresses redacted) |
| `research/opnsense-vm-requirements` | `b2a19ee` | Merged: research note, relocated to `docs/proxmox/opnsense-vm-requirements.md` |
| `research/switch-ap-shortlist` | `320dde0` | Merged: research note, relocated to `docs/proxmox/switch-ap-shortlist.md` |
| dangling reflog commit `3a5bf58` (no branch) | `3a5bf58` | Recovered and merged by PR #304 as `docs/proxmox/ipv6-handling.md`; the only unique file content found in unreachable commits |

The four research notes moved out of the never-declared `docs/research/` directory
into `docs/proxmox/` and are linked from `docs/proxmox/README.md`, following the
placement rule in [docs/repository-architecture.md](repository-architecture.md).

### Recovery refs already on the remote

| Remote ref | SHA | Content |
|---|---|---|
| `prestaged/recovery/proxmox-remote-operations-playbook-dev-20261216-160000` | `1a52ca37bdcbd42a06055a96a55bb052cf3fdbb0` | The recovered PBS read-back commit, also merged by PR #302 |
| `prestaged/worktree/proxmox-remote-operations-playbook-worktree-paperless-20261216-160000` | `639cd7d706060e6ea0c3f6ff85176370ac9ae907` | Untracked worktree state captured earlier: `odd/tasks/file-manager.md` (updated FM task log) and `.pi/pi-extensible-workflows/settings.json` (local model alias override) |
| `prestaged/worktree/-root-.herdr-worktrees-proxmox-remote-operations-playbook-worktree-paperless-20261216-163000` | `bcd9bee7ebedacdeda78f7f2ddf3ceb2a0580cdd` | Same tree as the ref above (identical tree hash), captured by a parallel session; either ref recovers the two files |
| `prestaged/dev-20261216-152240` | branch head | This consolidation branch; safe to delete once PR #302 is merged |
| `prestaged/handoff-sha-20261216` | `c17334e` | PR #303, records the merge SHA in the handoff |
| `prestaged/recovery/ipv6-research-20261216` | branch head | PR #304, restores the recovered IPv6 research note |

### Local-only refs that are intentionally NOT published

| Local ref(s) | Why not published | Evidence it carries no unique value |
|---|---|---|
| `backup/pre-scrub-dev` (`ec02155`), `backup/dev-pre-ip-rewrite` (`470efa9`), `docs/hl-50-tailscale-audit` (`3015b09`), nine `pi-extensible-workflows/*` temp branches | They hold **pre-redaction** revisions of documents whose private addresses, hostnames and guest IDs were scrubbed from published history. Publishing them again would re-expose what the scrub removed. | Every content-bearing commit has an equivalent commit in `dev` by `git patch-id --stable` (only redaction-only differences remain), or is an older revision of a document already superseded in `dev`. Verified 2026-12-16. |

No stash exists (`git stash list` is empty).

### Superseded branches that were NOT merged

| Branch | Tip SHA | Reason |
|---|---|---|
| `docs/host-optimization` | `c305f20` | Every differing file is an older revision of content already in `dev` (`agent-admission-control.md`, `host-optimization-audit.md`, `memory-and-swap-policy.md`, `benchmark-plan.md` identical) |
| `ticket/81-dns-survey` | `a076d98` | Older revision of `docs/proxmox/dns-ownership-survey-81.md`, `scripts/proxmox/dns-resolver-probe.py`, `tests/dns-probe/run.sh`; `dev` already has the newer IPv6/redaction commit `1011c6e` |
| `ticket/83-thinkcentre-roadmap` | `7227177` | `docs/proxmox/thinkcentre-roadmap-83.md` is byte-identical to `dev`; the rest is the same older `ticket/81` content |

### Reflog / dangling commit audit

`git fsck --unreachable --no-reflogs` on the old machine reported 58 unreachable
commits (workflow runtime snapshots, pre-redaction drafts, WIP stashes). Each was
checked against `dev`: 54 are superseded drafts (dev's version of every touched path
is equal or newer, or the draft is pre-redaction material), 3 touch only untracked
`.fast/` cache artifacts, and one file exists nowhere in `dev`:
`docs/research/ipv6-handling.md`, drafted in dangling commits `05e8453`, `4d0b3b6`,
`b353017`, `3a5bf58`. The most complete variant (`3a5bf58`, 117 lines) is restored by
PR #304 as `docs/proxmox/ipv6-handling.md`.

## 3. Worktrees and local state

38 worktrees were registered on the old machine (22 repository worktrees plus 16
transient workflow worktrees under `/root/.pi/workflows/projects/`). Every one is
clean except `worktree-paperless`, whose two untracked files are preserved by the
`prestaged/worktree/...-paperless-20261216-160000` ref above. Their paths are
machine-local and are not needed on the new server: recreating them is
`git worktree add ../<name> <branch>` from a fresh clone.

No submodules (`.gitmodules` absent) and no Git LFS objects are used
(`git lfs` is not installed and no pointer files exist).

## 4. Issues, pull requests and maps

- Open pull requests before this pass: none. PR #302 is opened and merged by the
  consolidation.
- Open issues at handoff (16): #263, #255, #248, #244, #206, #205, #93, #83, #63,
  #50, #38, #36, #34, #25, #19, #6.
- No issue acceptance criteria were satisfied by this pass, so no issue was closed
  or relabeled. #248/#244/#63 track the Document Intelligence workstream already
  merged through PRs #290-#301; #206/#205/#93 are the open isolation frontier; #263
  waits on a browser login; #50 (`ready-for-human`) is the repository rename gate.
- Wayfinder maps stay as they are; no map status changed.

## 5. Verification evidence (2026-12-16, consolidation branch `prestaged/dev-20261216-152240`)

| Gate | Result | Notes |
|---|---|---|
| Shell syntax (`bash -n`, `dash -n`) | PASS | every tracked `*.sh` |
| ShellCheck `-S warning` | PASS | every tracked `*.sh` |
| Markdown relative links | PASS | repository-wide |
| Privacy and secret scan | PASS | 205+ tracked text files |
| `tests/disk-health/run.sh` | PASS | offline |
| `tests/privacy-scan/run.sh` | PASS | 9 cases |
| YAML validation | PASS | all tracked `*.yml`/`*.yaml`, `!override`/`!reset` stripped as CI does |
| Trailing whitespace | PASS | `git grep` gate |
| `tests/dns-probe/run.sh` | PASS | offline responder |
| `tests/pbs-readback/run.sh` | PASS (3 passed, 0 failed) | run in a throwaway `ansible-core` 2.22.1 venv; see NOT RUN |
| GitHub Actions `checks` (PR #302) | PASS | same gates on the consolidation commit |

Explicitly **NOT RUN** on the consolidation commit or in this pass:

- `tests/pbs-readback/run.sh` in CI: `.github/workflows/checks.yml` does not run it,
  and `ansible-playbook` is not installed on the old host. The pass above used a
  temporary `/tmp` venv that is not a project dependency.
- Docker-backed suites (`tests/paperless`, `tests/benchmarks`, `tests/email`,
  `tests/signature`, `tests/restic-pilot`) and live-host checks: they need
  containers or a live Proxmox host.
- `ansible-lint`, `yamllint`, PowerShell AST parsing: not installed.
- The B1 two-deployment runtime drill has only parent-run evidence in PR #301; the
  independent verifier did not re-run it (static review only). The institutional
  residuals for #206 (proxy reachable from co-resident containers, proxy-as-pivot,
  browser login, IPv6 positive path, tests #93 items 1/3/4/7/9) remain open.

## 6. Portability: what the new server needs

### Operating system and architecture

- Linux x86_64. All repository scripts are POSIX `sh`/`bash`; one PowerShell script
  (`scripts/inject-virtio-drivers.ps1`) targets a Windows guest and is not part of
  the Linux workflow.
- Verified on the old host: Debian-family userland, `bash`, `dash`, `python3 3.13.5`,
  `git 2.47.3`, `gh 2.46.0`, `docker 26.1.5`, `shellcheck`, `node 22.23.4`,
  `npm 12.2.3`, `bun 1.4.4`, `jq 1.7`, `curl 8.14.1`, `xmllint`, `pwsh 7.6.6`.

### Required packages on the new server

- Base: `git`, `gh` (authenticated with a token that can push to the repo),
  `python3`, `bash`, `coreutils`.
- CI parity: `shellcheck`, and a PyYAML-capable `python3` (`apt install shellcheck
  python3-yaml` on Debian/Ubuntu). `xmllint` (`libxml2-utils`) for XML templates.
- Optional, for the Ansible role: `pip install ansible-core` (plus
  `ansible-galaxy collection install -r requirements.yml` for `community.proxmox
  2.1.0`). The role is controller-local and placeholder-only; no real host entry is
  tracked.
- Optional, for the Docker stacks: `docker` with Compose v2 (`docker compose`).
- NOT installed on the old host: `ansible`, `yamllint`, `ansible-lint`.

### Repository commands

```bash
git clone https://github.com/darkrei08/proxmox-remote-operations-playbook.git
cd proxmox-remote-operations-playbook
git switch dev
gh auth login   # or export GH_TOKEN

# CI-equivalent checks (all offline)
for f in $(git ls-files '*.sh'); do bash -n "$f"; done
shellcheck -S warning $(git ls-files '*.sh')
bash scripts/checks/privacy-scan.sh $(git ls-files '*.md' '*.sh' '*.yml' '*.yaml' '*.ps1' '*.cmd' ':!.github')
sh tests/disk-health/run.sh
bash tests/privacy-scan/run.sh
bash tests/dns-probe/run.sh
python3 - <<'PY'
import re, subprocess, yaml
files = subprocess.check_output(['git','ls-files','*.yml','*.yaml'], text=True).split()
for f in files:
    text = re.sub(r'!(?:override|reset)(?=\s)', '', open(f, encoding='utf-8').read())
    list(yaml.safe_load_all(text))
print('YAML OK', len(files))
PY

# Optional Ansible fixture test (needs ansible-playbook)
python3 -m venv .venv && . .venv/bin/activate && pip install ansible-core
sh tests/pbs-readback/run.sh
```

There is no build step, no lockfile, and no application database in this repository:
it is documentation, Ansible roles and offline test/benchmark harnesses plus
reference Docker Compose stacks.

### External services and integrations referenced by the documentation

- Proxmox VE node `pve.example` (placeholder), PBS datastore, TrueNAS NFS exports.
- Paperless-ngx stack (`stacks/paperless/`), optional Tika/Gotenberg, optional
  local LLM and embedder (`services/local-llm/`, `stacks/paperless-embedder-live93/`),
  EU DSS validator (`services/dss-validator/`, `stacks/signature-dss/`), Backrest
  (`stacks/backrest/`).
- These stacks are optional for development; none is required to run the offline
  checks above. Per-deployment secrets live in untracked `.env` files; only
  `stacks/paperless/.env.example` and `stacks/backrest/.env.example` are tracked.

### Environment variable names (no values tracked)

`COMPOSE_PROJECT_NAME`, `PAPERLESS_SECRET_KEY`, `PAPERLESS_DBPASS`,
`PAPERLESS_DBUSER`, `PAPERLESS_DBNAME`, `PAPERLESS_DBHOST`, `PAPERLESS_REDIS`,
`PAPERLESS_PORT`, `PAPERLESS_URL`, `PAPERLESS_ALLOWED_HOSTS`,
`PAPERLESS_CONSUME_DIR`, `PAPERLESS_OCR_MODE`, `PAPERLESS_OCR_LANGUAGE`,
`PAPERLESS_TIME_ZONE`, `POSTGRES_PASSWORD`, `POSTGRES_USER`, `POSTGRES_DB`,
`EMBED_API_KEY`, `EMBED_MODEL`, `EMBED_DIM`, `EMBED_PORT`, `LOCAL_LLM_API_KEY`,
`PAPERLESS_API_TOKEN`, `PAPERLESS_ADMIN_TOKEN`, `PAPERLESS_CONNECTOR_TOKEN`,
`DSS_PORT`, `DSS_TRUST_ANCHOR_DIR`, `FATTURAPA_SCHEMAS_DIR`,
`DISK_HEALTH_*` (`LOG`, `STATE`, `LOG_PATH`, `MAX_LOG_BYTES`, `LOCK_WAIT`,
`METRICS_FILE`, `NOTIFY_CMD`, `SBIN_DIRS`, `CAPACITY`, `TEMPERATURE`,
`THIN_DATA_*`, `THIN_METADATA_*`, `VG_FREE_*`), `ANSIBLE_PLAYBOOK`,
`PBS_FIXTURE_DIR`, `PROXMOX_HOST`, `GITHUB_TOKEN`, `VIRTIO_ISO`, `WIN_ISO`,
`VMID`.

### Machine-local paths in docs (not required to clone or test)

Documented paths such as `/root/backup-prep/staging`, `/root/fbq-*`,
`/root/disk-health-backup-20261210-175344`, `/root/.mozilla/firefox/remote`,
`/root/.cache/cdp-profile`, `/root/.ssh/*`, `/root/.config/gh-token.env` are
evidence of past live runs on the old machine. Two references point at sibling
local repositories that are NOT part of this repository:
`benchmarks/vertical_209_runner.py` (`/root/.herdr/worktrees/second-brain-backend/stab209`)
and `docs/document-intelligence/media-distillation-integration.md`
(`/root/git/personale/media-distillation-toolkit`). Neither is needed for offline
checks; each is maintained in its own repository by its own session.

### Agent tooling (Pi / Herdr), optional for development

The repository's agent conventions live in `AGENTS.md` and `docs/agents/`. The
orchestration stack used on the old host (Pi, Herdr, `pi-extensible-workflows`,
`pi-ext-roles`, `pi-herdr-orchestration`, `pi-model-fit`, `pi-data-search`,
`pi-product-engineering`, the Gentle AI skills, BrowserOS neo, the local
CLIProxyAPI at `127.0.0.1:8317`) is a machine-local installation under `/root/.pi`,
`/root/.agents/skills` and `/root/.local/bin`. It is not pinned by this repository
and nothing in the offline checks depends on it. `.pi/pi-extensible-workflows/settings.json`
is a local model-alias override, preserved only in the worktree recovery ref above.

## 7. Known defects, blockers and unfinished activities

- #206 / #205 / #93 isolation frontier: independent security review is
  ACCEPT-WITH-RESIDUALS; open items are proxy reachability from co-resident
  containers, proxy as a governed pivot, browser login (visual) NOT RUN, IPv6
  positive path NOT VERIFIED, and tests #93 items 1, 3, 4, 7, 9 plus test 6/8
  residuals. No firewall change was made.
- B1 two-deployment runtime drill (PR #301, `feat/b1-two-deployment-drill`): PASS
  is parent-run only; the independent verifier did not re-run it.
- #263 File Manager browser walkthrough and credential enrollment: NOT RUN (browser
  profile could not reach the guest).
- #50 repository rename to `homelab`: `ready-for-human`, not executed.
- #6 OPNsense/VLAN and #19 host optimization maps: documentation and research
  delivered; live network/storage changes wait on operator approval.
- No authorized offsite backup destination was configured on the old host (no
  restic/Backrest/PBS environment variables, no configured backup remote). The Git
  remote is therefore the only verified off-host copy of this repository; non-Git
  secrets (SSH keys, `gh` token, `.env` files, API tokens) were NOT backed up and
  must be reissued or recreated on the new server.

## 8. Backup inventory and recovery instructions

| Asset | Location | Verified |
|---|---|---|
| All repository refs and history | `origin` (GitHub, public) | `git ls-remote` matched every pushed SHA |
| Consolidation branch | `origin/prestaged/dev-20261216-152240` | Pushed, SHA verified |
| Recovered PBS readback commit | `origin/prestaged/recovery/...-dev-20261216-160000` | Pushed, SHA verified |
| Untracked worktree files | `origin/prestaged/worktree/...-paperless-20261216-160000` | Pushed, SHA verified |
| Pre-redaction backups (5 branches + 9 temp branches) | **old machine only, intentionally** | Not publishable; content superseded (patch-id evidence in section 2) |
| Secrets and local env files | **old machine only** | Outside Git by policy; recreate on the new server |
| Other local repositories on the old host | their own repositories | Out of scope for this handoff |

Recovery on the new server:

```bash
git clone https://github.com/darkrei08/proxmox-remote-operations-playbook.git
cd proxmox-remote-operations-playbook
git fetch origin 'refs/heads/prestaged/*:refs/remotes/origin/prestaged/*'
git switch dev
git log -1 --oneline            # expected: merge commit of PR #302
```

If the worktree recovery ref is ever needed:
`git show origin/prestaged/worktree/proxmox-remote-operations-playbook-worktree-paperless-20261216-160000:odd/tasks/file-manager.md`.

## 9. Next recommended actionable issue

Take **#206** (`STAB-06: resolve isolation frontier #93`) next: re-run the B1
runtime drill from a fresh clone, then close the R1 proxy and IPv6 probes. It is the
only blocker that keeps the Document Intelligence qualification from being
institutionally complete. `#263` (File Manager browser check) is the cheapest
follow-up if a browser profile is available.
