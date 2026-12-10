# setup-ai 4.0.11 validation plan

## Scope

Validate the known installer regressions from the Proxmox matrix without broadening the change:

- verify that the published `@darkrei08/setup-ai@4.0.11` artifact contains the `uv` provisioning fix from `c4af375`;
- run package checks and effective installer commands in disposable Debian 13, Arch Linux, and Fedora 44 LXCs;
- run the package checks and effective installer commands in Windows VM <windows-test-vmid> through QEMU Guest Agent;
- classify each result as `PASS`, `FAIL`, or `BLOCKED` and retain the exact command and proving output outside Git when logs contain machine details.

## Decisions

1. The npm registry is authoritative for published-artifact tests. `npm view @darkrei08/setup-ai@4.0.11 version` is currently `4.0.11`, so the matrix will use npm 4.0.11 rather than a source tarball.
2. No npm credentials will be placed in guests, the repository, or logs. Public installation must work without login.
3. Disposable LXC IDs will be created only for this run and destroyed with `--purge` after each case. Existing guests, including Windows VM <windows-test-vmid>, are protected.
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

- **Artifact gate: PASS.** `npm view @darkrei08/setup-ai@4.0.11 version` returns `4.0.11` on the runner and inside every guest. Tarball integrity was verified separately on the runner, not in the guests: the registry tarball was 230108 bytes, its SHA-512 matched `dist.integrity`, and the unpacked `package.json` reported `4.0.11`.
- **Guest gate: PASS.** Debian 13 (Node 20.19.2), Arch Linux (Node 26.13.1), Fedora 44 (Node 22.23.1), and Windows VM <windows-test-vmid> (Node 26.13.1) each recorded runtime versions before the installer ran. Every disposable LXC was unprivileged with `nesting=1`; the no-nesting profile was not exercised.
- **Effective-install gate: FAIL.** Package checks and the full dry-run passed on all four platforms. `graphify` 0.9.125 and `llmlingua` 0.2.2 with CPU-only `torch` 2.6.0+cpu installed and verified on Debian, Arch, and Fedora, and `llmlingua` also on Windows, which confirms the `uv` fix. Effective core and `--all` still fail on the `dotenv` module on Linux (missing `gentle-ai` package skill on Debian and Arch, `Unsupported Linux distribution: ID=fedora` on Fedora 44) and on the `base`/`winget` boundary on Windows; `graphify` additionally needs MSVC 14+ on Windows.
- **Cleanup gate: PASS.** The five disposable CTs were stopped and destroyed with `--purge`; configuration lookups returned absent and no matching LVM volume remained. Windows VM <windows-test-vmid> was retained and has no installer process left.
- **Corrections to intermediate notes.** CT <disposable-vmid> (Arch) stopped while connecting to the mirrors and CT <disposable-vmid> (Fedora) stopped during DNS resolution; both are retained as historical `BLOCKED` evidence and their immediate cause is not established by their logs. The Arch template's uninitialized pacman keyring appeared in the first attempt of CT <disposable-vmid> after its network gate passed, not in CT <disposable-vmid>. A sibling LXC and the Proxmox host later reached the same endpoints with HTTP 200, which shows reachability at that later moment but does not retroactively explain the blocked attempts. CT <disposable-vmid> and CT <disposable-vmid> were then re-executed with a reachability gate, a package-manager retry, and `pacman-key --init && pacman-key --populate archlinux`; both now have executed `FAIL` evidence that supersedes the `BLOCKED` rows without rewriting them.
- **Windows package checks.** 4.0.11 `npm.cmd test` passed on VM <windows-test-vmid>, including the launcher-flags fixture that failed with `spawn EINVAL` under 4.0.8; the dry-run is classified from exit 0 plus `DRY RUN: nothing was installed, nothing was written` because the Windows launcher does not emit `outcome=dry-run`.
