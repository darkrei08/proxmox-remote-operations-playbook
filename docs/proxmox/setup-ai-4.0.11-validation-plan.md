# setup-ai 4.0.11 validation plan

## Scope

Validate the known installer regressions from the Proxmox matrix without broadening the change:

- verify that the published `@darkrei08/setup-ai@4.0.11` artifact contains the `uv` provisioning fix from `c4af375`;
- run package checks and effective installer commands in disposable Debian 13, Arch Linux, and Fedora 44 LXCs;
- run the package checks and effective installer commands in Windows VM 136 through QEMU Guest Agent;
- classify each result as `PASS`, `FAIL`, or `BLOCKED` and retain the exact command and proving output outside Git when logs contain machine details.

## Decisions

1. The npm registry is authoritative for published-artifact tests. `npm view @darkrei08/setup-ai@4.0.11 version` is currently `4.0.11`, so the matrix will use npm 4.0.11 rather than a source tarball.
2. No npm credentials will be placed in guests, the repository, or logs. Public installation must work without login.
3. Disposable LXC IDs will be created only for this run and destroyed with `--purge` after each case. Existing guests, including Windows VM 136, are protected.
4. Fedora `dotenv/setup_env.sh` support and Windows `winget` availability are separate prerequisites. A failure at either boundary remains `FAIL` or `BLOCKED`; it is not waived by the `uv` fix.
5. The local source-equivalent graphify proof is evidence for the changed code only. It is not substituted for the published-artifact matrix now that 4.0.11 is visible.

## Stage gates

- **Artifact gate:** package version, tarball integrity, and package checks pass.
- **Guest gate:** each disposable guest has runtime versions recorded before installer execution.
- **Effective-install gate:** run `setup-ai --yes --verbose` and `setup-ai --all --yes --verbose`; record module and step summaries.
- **Cleanup gate:** verify every temporary LXC is stopped, purged, absent from inventory, and has no matching storage volume.
- **Documentation gate:** update `docs/proxmox/test-matrix.md` with artifact provenance and per-case status only after the command evidence is available.

## Outcome

Run date 2026-12-03. Results are recorded in [test-matrix.md](test-matrix.md) and [compatibility-matrix.md](compatibility-matrix.md).

- **Artifact gate: PASS.** `npm view @darkrei08/setup-ai@4.0.11 version` returns `4.0.11` on the runner and inside every guest.
- **Guest gate: PASS.** Debian 13 (Node 20.19.2), Arch Linux (Node 26.13.1), Fedora 44 (Node 22.23.1), and Windows VM 136 (Node 26.13.1) each recorded runtime versions before the installer ran.
- **Effective-install gate: FAIL.** Package checks and the full dry-run passed on all four platforms. `graphify` 0.9.125 and `llmlingua` 0.2.2 with CPU-only `torch` 2.6.0+cpu installed and verified on Debian, Arch, and Fedora, and `llmlingua` also on Windows, which confirms the `uv` fix. Effective core and `--all` still fail on the `dotenv` module on Linux (missing `gentle-ai` package skill on Debian and Arch, `Unsupported Linux distribution: ID=fedora` on Fedora 44) and on the `base`/`winget` boundary on Windows; `graphify` additionally needs MSVC 14+ on Windows.
- **Cleanup gate: PASS.** Disposable CTs 143, 144, 145, 146, and 147 were stopped and destroyed with `--purge`; configuration lookups returned absent and no matching LVM volume remained. Windows VM 136 was retained and has no installer process left.
- **Corrections to intermediate notes.** The first Arch and Fedora attempts were reported as mirror `BLOCKED`. They were cold-start DNS failures and an uninitialized Arch pacman keyring; a sibling LXC reached the Arch mirrors with HTTP 200 and the Proxmox host fetched the Fedora metalink with HTTP 200. The rows were re-executed as CTs 146 and 147 with a reachability gate, a package-manager retry, and `pacman-key --init && pacman-key --populate archlinux`, and both now have executed `FAIL` evidence instead of `BLOCKED`.
