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
