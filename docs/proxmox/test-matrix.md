# Test matrix

## Published artifact

The verified artifact is `@darkrei08/setup-ai@4.0.6` from npm:

```bash
npm view @darkrei08/setup-ai@4.0.6 version
```

Expected output: `4.0.6`.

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

## Latest authorized disposable-LXC results

The latest run repeated the exact five checks in disposable unprivileged LXC guests. Hostnames and guest IDs are intentionally omitted from this shared document.

| Guest family | Runtime | Package checks | Installer audit | Status and evidence |
|---|---|---|---|---|
| Debian 13 | Node 20.19.2, npm 9.2.0, Bun 1.4.5, TOON 2.3.0 | PASS: syntax, `npm test`, and `--list` | FAIL: non-NVM errors despite exit 0 and `modules_failed=0` | Errors remain in the published npm artifact `4.0.6`; local source fix `4193299` is not published. Reported: `pi`, `node` (Node 20 is below the required version), `herdr`, `codex`, `antigravity`, and `gentle-ai`. PASS only after a real Debian LXC run uses the published candidate release, exits 0, and documents `modules_failed=0`. |
| Arch Linux | Node 26.13.1, npm 12.2.3, Bun 1.4.5, TOON 2.3.0 | PASS: syntax, `npm test`, and `--list` | FAIL: non-NVM errors despite exit 0 and `modules_failed=0` | Errors remain in the published npm artifact `4.0.6`; local source fix `4193299` is not published. Reported: `pi`, `pi-workflows-node`, `herdr`, `codex`, `antigravity`, and `gentle-ai`. PASS only after a real Arch LXC run uses the published candidate release, exits 0, and documents `modules_failed=0`. |
| Fedora 44 | Node 22.23.1, npm 10.9.8, Bun 1.4.5, TOON 2.3.0 | PASS: syntax, `npm test`, and `--list` | FAIL: non-NVM errors despite exit 0 and `modules_failed=0` | Errors remain in the published npm artifact `4.0.6`; local source fix `4193299` is not published. Reported: `pi`, `pi-workflows-node`, `herdr`, `codex`, `antigravity`, and `gentle-ai`. PASS only after a real Fedora LXC run uses the published candidate release, exits 0, and documents `modules_failed=0`. |

Cleanup was verified after each latest row: the documented destroy-and-purge command exited 0, each disposable guest was absent from the Proxmox inventory, configuration lookup returned the expected absent result, and its matching storage volume was absent. Existing guests were not touched. The latest status supersedes the older `PASS` rows for compatibility decisions; it does not claim that the failing modules have been fixed.

## Local source correction validation

A local source correction was committed as `4193299` on the separate `setup-ai` repository branch `fix/dry-run-module-plans`. Release commit `bc020ff` prepared candidate `4.0.7`; it was merged to setup-ai `dev` (`fd55597`), promoted to `main` (`0dfb2ab`), and tagged `v4.0.7`. The trusted publication workflow `47091784629` passed, but the npm registry still reports latest `4.0.6` and does not yet expose `4.0.7`; registry publication is therefore not verified and the published-artifact matrix remains on `4.0.6`.

Focused validation of that source commit passed:

```text
bash setup-ai.sh --dry-run --yes
exit=0; outcome=dry-run; modules_success=18; modules_failed=0; steps_failed=0
bash -n setup-ai.sh
node --check bin/setup-ai.mjs
npm test
PowerShell parse check
```

The corrected dry-run no longer reports false installer/package read-back errors for `pi`, `pi-workflows`, `herdr`, `codex`, or `antigravity`, and treats pre-install Node.js 20 as a pending planned upgrade. The full `--all` run still reports a `gentle-ai` `installer_missing` read-back because that module is outside commit `4193299`; its rows remain `FAIL` under the strict rule. Re-run the disposable-LXC matrix against the verified npm artifact after registry propagation and resolve the remaining `gentle-ai` error before changing any compatibility status to `PASS`.

## Docker fallback execution

The approved Proxmox host route was unavailable from this runner: the read-only SSH host check failed at DNS resolution. The documented Docker fallback was executed instead against the locally packed `@darkrei08/setup-ai@4.0.7` tarball, not the npm registry artifact.

| Family | Image digest | Runtime | Checks | Result |
|---|---|---|---|---|
| Debian | `debian@sha256:3cda3ca472ce45507a5109c6a3907093e24d9ae67d55954c9a07a45665dafba2` | Node 20.19.2, npm 9.2.0, Bun 1.4.5 | Syntax, `npm test`, `--list`, full dry-run | Exit 0; `modules_failed=0`; `steps_failed=0`; FAIL because `gentle-ai` logged `installer_missing` |
| Arch | `archlinux@sha256:2c5ac1ad1892a11f26b77c0de62d15556ab4b11e97c166db9706f13e35ab77a7` | Node 26.13.1, npm 12.2.3, Bun 1.4.5 | Syntax, `npm test`, `--list`, full dry-run | Exit 0; `modules_failed=0`; `steps_failed=0`; FAIL because `gentle-ai` logged `installer_missing` |
| Fedora | `fedora@sha256:15da97ed9aa94dd3d92c3925eb89520f6c80e07ea7ee24cba848d1f8b6912b3e` | Node 22.23.1, npm 10.9.8, Bun 1.4.5 | Syntax, `npm test`, `--list`, full dry-run | Exit 0; `modules_failed=0`; `steps_failed=0`; FAIL because `gentle-ai` logged `installer_missing` |

These are container fallback results, not Proxmox LXC compatibility results. The exact redacted logs are retained outside Git under `/tmp/setup-ai-docker-evidence/`; no disposable Docker containers remain. The npm-based matrix remains pending until `npm view @darkrei08/setup-ai@4.0.7 version` returns `4.0.7`.

## Windows status

| Guest | Runtime | Package tests | Installer audit | Notes |
|---|---|---|---|---|
| Windows 11 Pro / VM 136 | not installed | NOT RUN | NOT RUN | VirtIO drivers, qemu-ga, VirtIO NIC, and `discard=on` verified; setup-ai audit still pending |

Windows acceptance commands after installation:

```powershell
node --version
pwsh --version
npm view @darkrei08/setup-ai@4.0.6 version
npm install --global @darkrei08/setup-ai@4.0.6
setup-ai --list
setup-ai --dry-run --all --verbose
```

## Safety boundaries

- Do not run `--all --yes` on production machines.
- Do not run Docker-in-LXC matrix tests unless nesting and Docker installation are explicitly part of the test.
- Keep package caches and logs inside the guest or a local ignored artifact directory.
- Record exact runtime versions and guest address after every rebuild.
