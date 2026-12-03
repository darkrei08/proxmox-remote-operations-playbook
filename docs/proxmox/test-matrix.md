# Test matrix

## Published artifact

The verified artifact is `@darkrei08/setup-ai@4.0.9` from npm:

```bash
npm view @darkrei08/setup-ai@4.0.9 version
```

Expected output: `4.0.9`.

## Guest audit

The guest audit installs required runtime dependencies in the test guest, downloads the published tarball, and runs the package's public checks. Prefer the disposable Proxmox LXC route. If no approved Proxmox host is reachable, use the Docker fallback documented in [compatibility-matrix.md](compatibility-matrix.md) and label the result as container evidence, not LXC compatibility:

```bash
docker run --rm --read-only --tmpfs /tmp --tmpfs /root --tmpfs /work <pinned-image> sh -ceu '<exact checks>'
```

Record the fallback reason, pinned image tag, exact command, exit code, proving output, and cleanup. A Docker result does not convert an unexecuted Proxmox LXC row to `PASS`.

The published package checks are:

```bash
bash -n setup-ai.sh
node --check bin/setup-ai.mjs
npm test
node bin/setup-ai.mjs --list
node bin/setup-ai.mjs --dry-run --all --verbose
```

`--dry-run` is the safe installer audit. It must report `outcome=dry-run` and `nothing was installed, nothing was written`. A zero exit code or `modules_failed=0` is not sufficient for a `PASS`: this matrix also classifies any non-waived module error as `FAIL`. NVM-only warnings may be waived when explicitly documented.

## Historical results

The earlier rows are retained as historical evidence for older disposable guests. They are not the latest status for the published artifact.

| Guest family | Runtime | Package checks | Installer audit | Notes |
|---|---|---|---|---|
| Debian 13 | Node 20.19.2, Bun, TOON 2.3.0 | PASS | PASS, 26 modules | Historical run; dry-run reported missing `/root/.nvm/nvm.sh` as a non-fatal warning |
| Arch Linux | Node 26.13.1, Bun, TOON 2.3.0 | PASS | PASS, 26 modules | Historical run; pacman sandbox was disabled and the base system was upgraded |
| Fedora 44 | Node 22.23.1, Bun, TOON 2.3.0 | PASS | PASS, 26 modules | Historical run; dry-run reported missing `/root/.nvm/nvm.sh` as a non-fatal warning |

## Historical package and dry-run-only results (4.0.8)

The latest run repeated the exact five checks in disposable unprivileged LXC guests. Hostnames and guest IDs are intentionally omitted from this shared document.

| Guest family | Runtime | Package checks | Installer audit | Status and evidence |
|---|---|---|---|---|
| Debian 13 | Node 20.19.2, npm 9.2.0, Bun 1.4.5, TOON 2.3.0 | PASS: syntax, `npm test`, and `--list` | PASS: published 4.0.8 dry-run exited 0 with 26 modules, `modules_failed=0`, and `steps_failed=0` | The only warning was the documented missing `/root/.nvm/nvm.sh`; Node 20 was below the requested runtime and the dry-run planned the NVM upgrade. This NVM-only warning is waived by the matrix rule. |
| Arch Linux | Node 26.13.1, npm 12.2.3, Bun 1.4.5, TOON 2.3.0 | PASS: syntax, `npm test`, and `--list` | PASS: published 4.0.8 dry-run exited 0 with 26 modules, `modules_failed=0`, and `steps_failed=0` | DHCP supplied no guest address, so the disposable guest received temporary static guest networking before the package checks; the private address and gateway are retained only in the operator's execution record. No non-waived installer errors remained. |
| Fedora 44 | Node 22.23.1, npm 10.9.8, Bun 1.4.5, TOON 2.3.0 | PASS: syntax, `npm test`, and `--list` | PASS: published 4.0.8 dry-run exited 0 with 26 modules, `modules_failed=0`, and `steps_failed=0` | Node 22.23.1 satisfied the package runtime requirement; no non-waived installer errors remained. |

Cleanup was verified after each latest row: `pct stop` followed by `pct destroy --purge` removed all three disposable guests, each guest was absent from the Proxmox inventory, configuration lookup returned the expected absent result, and each matching storage volume was absent. Existing guests were not touched. The latest published-artifact status supersedes the older `FAIL` rows for compatibility decisions.

## Published 4.0.9 effective-install validation

A separate operator-authorized run used disposable unprivileged Proxmox LXC guests for Debian 13, Arch Linux, and Fedora 44, then used the retained Windows test VM 136. The published package was installed from npm, package tests and the dry-run passed, and the effective core and `--all` installers were invoked. The effective installer results are `FAIL`, not compatibility passes:

| Guest | Package install, tests, list, dry-run | Effective core install | Effective `--all` install | Result |
|---|---|---|---|---|
| Debian 13 (temporary CT) | PASS | FAIL: `dotenv/setup_env.sh` returned 1 after 377 seconds | FAIL: `graphify` stopped because `uv` was not present (exit 127) | FAIL |
| Arch Linux (temporary CT) | PASS | FAIL: `dotenv/setup_env.sh` returned 1 after 198 seconds | FAIL: `graphify` stopped because `uv` was not present (exit 127) | FAIL |
| Fedora 44 (temporary CT) | PASS | FAIL: `dotenv/setup_env.sh` returned 1 after 74 seconds | FAIL: `graphify` stopped because `uv` was not present (exit 127) | FAIL |
| Windows 11 Pro VM 136 | PASS: npm install, TOON prerequisite, `npm test`, `--list`, and dry-run | FAIL: Windows base module requires unavailable `winget` to install `Git.Git` | FAIL: same base-module failure | FAIL |

The Linux package checks included `bash -n`, `node --check`, `npm test`, `--list`, and `--dry-run --all --verbose`. The effective Linux commands were `setup-ai --yes --verbose` and `setup-ai --all --yes --verbose`. The Arch run required the documented guest-local `DisableSandboxFilesystem` and `DisableSandboxSyscalls` settings because the Proxmox LXC kernel lacks Landlock support; this workaround was applied only inside the disposable guest. Temporary CTs 140, 141, and 142 were stopped, purged, and verified absent; their matching LVM volumes were also absent. The Windows VM was retained as the existing test guest.

The detailed unredacted command logs are retained outside Git under `/tmp/setup-ai-409-lxc-140-rerun.log`, `/tmp/setup-ai-409-lxc-141-rerun.log`, `/tmp/setup-ai-409-lxc-142.log`, and `/tmp/setup-ai-409-windows-vm136-effective-rerun.json`.

## Source correction and publication

The dry-run read-back correction was committed as `fe7dde4` in the separate `setup-ai` repository. Source `dev` contains merge `340f361`, source `main` contains merge `56977d5`, tag `v4.0.8` was pushed, and trusted publication workflow `47094281265` passed. The npm registry now verifies the published artifacts:

```text
npm view @darkrei08/setup-ai@4.0.8 version
4.0.8
npm view @darkrei08/setup-ai@4.0.9 version
4.0.9
```

The 4.0.9 publication was accepted by the trusted workflow and later became visible in the npm registry. The effective-install validation above is the first recorded run against 4.0.9.

The 4.0.10 source correction adds guarded official `uv` provisioning for the optional graphify and LLMLingua modules. It was committed as `c4af375`, released as `84f1d31`, merged to source `main` as `efbf475`, and tagged `v4.0.10`. Trusted workflow `47124996308` passed the release and npm publish jobs. At the time of this documentation update, the npm registry still returned `404` for `@darkrei08/setup-ai@4.0.10` and `latest` remained `4.0.9`; the publish log says npm is processing the package. A manual retry, workflow `47126035601`, correctly failed with npm `409 Cannot publish over previously staged version "4.0.10"`, confirming that the version is staged but not yet registry-visible. Therefore no 4.0.10 effective-install result is claimed yet.

A separate local source-equivalent probe exercised the changed Bash path with a temporary `HOME` and a `PATH` that hid the host `uv`: `HOME=<temporary> PATH=/usr/bin:/bin:/usr/local/bin CI=1 bash setup-ai.sh --only graphify --yes --verbose`. It installed official `uv` 0.13.12, installed `graphifyy[mcp]` 0.9.125 with `mcp`, verified `graphify` and `graphify-mcp`, and ended with `outcome=success`, `modules_failed=0`, and `steps_failed=0`. This is source evidence only, not a published 4.0.10 compatibility result.

Because npm retained the inaccessible staged 4.0.10 reservation, the same contents were reissued as 4.0.11: source commit `0ed85d0`, merged to `main` as `98a4ad9`, tag `v4.0.11`, and trusted workflow `47130670807` passed. The registry still returned `404` for `@darkrei08/setup-ai@4.0.11` during the first post-publish check, so the effective matrix remains pending registry visibility.

Focused source validation passed (`bash -n`, Node syntax, `npm test`, PowerShell parse, and full dry-run with `exit=0`, `modules_failed=0`, `steps_failed=0`). The final disposable-LXC matrix below validates the published artifact, not the local source tree. The earlier 4.0.7 candidate never became the verified registry artifact and is retained only as historical fallback evidence.

## Docker fallback execution

The approved Proxmox host route was unavailable from this runner: the read-only SSH host check failed at DNS resolution. The documented Docker fallback was executed instead against the locally packed `@darkrei08/setup-ai@4.0.7` tarball, not the npm registry artifact.

| Family | Image digest | Runtime | Checks | Result |
|---|---|---|---|---|
| Debian | `debian@sha256:3cda3ca472ce45507a5109c6a3907093e24d9ae67d55954c9a07a45665dafba2` | Node 20.19.2, npm 9.2.0, Bun 1.4.5 | Syntax, `npm test`, `--list`, full dry-run | Exit 0; `modules_failed=0`; `steps_failed=0`; FAIL because `gentle-ai` logged `installer_missing` |
| Arch | `archlinux@sha256:2c5ac1ad1892a11f26b77c0de62d15556ab4b11e97c166db9706f13e35ab77a7` | Node 26.13.1, npm 12.2.3, Bun 1.4.5 | Syntax, `npm test`, `--list`, full dry-run | Exit 0; `modules_failed=0`; `steps_failed=0`; FAIL because `gentle-ai` logged `installer_missing` |
| Fedora | `fedora@sha256:15da97ed9aa94dd3d92c3925eb89520f6c80e07ea7ee24cba848d1f8b6912b3e` | Node 22.23.1, npm 10.9.8, Bun 1.4.5 | Syntax, `npm test`, `--list`, full dry-run | Exit 0; `modules_failed=0`; `steps_failed=0`; FAIL because `gentle-ai` logged `installer_missing` |

These are container fallback results, not Proxmox LXC compatibility results. The exact redacted logs are retained outside Git under `/tmp/setup-ai-docker-evidence/`; no disposable Docker containers remain. The later real-LXC matrix supersedes this fallback for Debian, Arch, and Fedora compatibility; these Docker rows remain historical container evidence.

## Windows status

The historical 4.0.8 package-test fixture result remains below for traceability. The 4.0.9 effective-install result is recorded in the published 4.0.9 validation section above.

| Guest | Runtime | Package tests | Installer audit | Status and evidence |
|---|---|---|---|---|
| Windows 11 Pro test VM | Node 26.13.1, PowerShell 7.6.10 | FAIL: `node --check` passed, but `npm.cmd test` failed in `tests/launcher-flags.test.mjs` with `spawn EINVAL` | PASS: npm registry returned 4.0.8, global install succeeded, `--list` passed, and `--dry-run --all --verbose` exited 0 with `matrix_row=PASS` | The published 4.0.8 Windows launcher test creates a `.cmd` PowerShell stub and invokes it through `spawnSync` without a shell, producing `spawn EINVAL` on Windows. A temporary guest-agent reproduction confirmed the cause: direct `spawnSync` returned `EINVAL`, while the same stub with `shell: true` exited 0 and printed `stub-ok`. The temporary evidence directory was removed and verified absent. The installer dry-run itself completed with no module failures. The existing test VM was retained; no destroy or cleanup was requested. |

The guest-agent run used `npm.cmd` and `setup-ai.cmd` because the PowerShell execution policy blocks `npm.ps1`; no execution-policy change was made.

Windows acceptance commands:

```powershell
node --version
pwsh --version
npm.cmd view @darkrei08/setup-ai@4.0.8 version
npm.cmd install --global @darkrei08/setup-ai@4.0.8
setup-ai.cmd --list
setup-ai.cmd --dry-run --all --verbose
```

## Safety boundaries

- Do not run `--all --yes` on production machines.
- Do not run Docker-in-LXC matrix tests unless nesting and Docker installation are explicitly part of the test.
- Keep package caches and logs inside the guest or a local ignored artifact directory.
- Record exact runtime versions and guest address after every rebuild.
