# Test matrix

## Published artifact

The verified artifact is `@darkrei08/setup-ai@4.0.6` from npm:

```bash
npm view @darkrei08/setup-ai@4.0.6 version
```

Expected output: `4.0.6`.

## Guest audit

The guest audit installs required runtime dependencies in the test guest, downloads the published tarball, and runs the package's public checks:

```bash
bash -n setup-ai.sh
node --check bin/setup-ai.mjs
npm test
node bin/setup-ai.mjs --list
node bin/setup-ai.mjs --dry-run --all --verbose
```

`--dry-run` is the safe installer audit. It must report `outcome=dry-run`, `modules_failed=0`, and `nothing was installed, nothing was written`.

## Current results

| Guest | Runtime | Package tests | Installer audit | Notes |
|---|---|---|---|---|
| Debian 13 / CT 130 | Node 20.19.2, Bun, TOON 2.3.0 | PASS | PASS, 26 modules | dry-run reports missing `/root/.nvm/nvm.sh` as a non-fatal warning |
| Arch Linux / CT 133 | Node 26.13.1, Bun, TOON 2.3.0 | PASS | PASS, 26 modules | pacman sandbox disabled and base system upgraded because the snapshot was stale |
| Fedora 44 / CT 134 | Node 22.23.1, Bun, TOON 2.3.0 | PASS | PASS, 26 modules | dry-run reports missing `/root/.nvm/nvm.sh` as a non-fatal warning |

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
