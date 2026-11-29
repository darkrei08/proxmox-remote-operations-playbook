# LXC capability evidence and Docker-only fallback

This page records why ephemeral LXC containers were not used for Pi compatibility
checks, and which bounded Docker path replaces them. It contains no host access,
no credentials, and no live-verified LXC result.

## Source

- Source ticket: [P-Erdr #59, "Determine safe host-node LXC access for Pi compatibility checks"](https://github.com/darkrei08/pi-herdr-orchestration/issues/59) (CLOSED)
- Parent ticket: [P-Erdr #52, "Define a cross-platform Pi 1.6 tooling and Docker/LXC compatibility route"](https://github.com/darkrei08/pi-herdr-orchestration/issues/52)
- Local ticket: [issue #2, "Map P-Erdr #59 host-node LXC access evidence into playbook"](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/2)

## Question

Once the Docker compatibility matrix was defined, could the host safely create
ephemeral LXC containers on the node running Pi, and how would Pi reach them for
the same compatibility checks? The investigation had to establish available LXC
tooling, required privileges, images, networking, isolation, cleanup and failure
handling, or record the precise blocker and the Docker-only fallback.

## Evidence summary

The source ticket is closed as **BLOCKED for LXC** and **PASS for Docker fallback
availability**. Both results describe capability discovery only. No compatibility
row was executed through LXC, and no Docker row was executed by that
investigation.

### Verified facts

- The test session ran inside a privileged LXC container on a Proxmox kernel. It
  was **not** running on the Proxmox node itself.
- `lxc-*`, `incus`, `lxd`, `pct`, and `lxc-user-nic` were absent from that
  environment.
- No LXC state directories and no rootfs cache were present.
- `/dev/lxc`, lxcfs, and the AppArmor/container-management paths were
  unavailable.
- The hosting node was not reachable on the tested SSH and API ports.
- Docker 26.1.5 was available with cgroup v2 and the overlay2 storage driver.
- 23 containers were already running and only about 3.1 GB of memory was free.
- No container was created or run during the investigation.
- No packages, services, network configuration, repository files, commits, or
  releases were changed.
- One temporary cgroup writability probe was performed and its directory was
  removed. The source ticket records that no residue remained. This was a
  bounded, restored-state probe, not a container test.

### NOT VERIFIED

- Whether the Proxmox node can create ephemeral LXC containers at all.
- Which LXC or Incus tooling, privileges, and images exist on the Proxmox node.
- Nested LXC on this kernel and privilege set.
- Any LXC networking, isolation, cleanup, or failure-handling behavior.
- Any Pi 1.6 tooling row executed inside an LXC container.
- Any Docker row executed by the source investigation, including image pulls.
- Behavior after the missing images are pulled; pulling requires explicit network
  authorization and was not attempted.

The PiWorkflow run and its recorded evidence live in the source ticket comment;
this playbook does not duplicate environment-specific run identifiers.

## Blocker

The environment that needed LXC had no LXC userspace, no LXC state, and no
authorized route to the node that could provide them. Running `pct`, `lxc-*`, or
Incus from inside the privileged container would not have tested the Proxmox
node, so nested LXC was rejected instead of attempted.

Reopen the LXC track only when the operator supplies either:

- an authorized route to the Proxmox node running Pi, or
- a separate host that already provides LXC tooling and images.

Until then, document LXC capability as **BLOCKED**, not as untested-but-likely.

## Docker-only fallback

The fallback uses Docker on the same host, sequentially, with no host network,
no added capabilities, and no persistent state. It is non-destructive by
construction: every row is disposable and no row mutates the host, the
repository, or another container.

Preconditions:

1. Required images are already present locally. Do not pull images without
   explicit network authorization.
2. Host memory headroom is checked first. The source observation of 23 running
   containers and about 3.1 GB free memory is a warning, not a permanent
   guarantee.
3. The repository is mounted read-only. Only a scratch directory is writable.

Bounded row template:

```bash
docker run --rm \
  --network none \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --read-only \
  --pids-limit 256 \
  --cpus 1.0 \
  --memory 1g \
  --memory-swap 1g \
  --tmpfs /tmp:rw,noexec,nosuid,size=256m \
  --mount type=bind,src="$PWD",dst=/src,readonly \
  --workdir /src \
  <image-ref> \
  <bounded-command>
```

Rules for each row:

- Run one row at a time and wait for it to exit before starting the next.
- Capture stdout, stderr, and the exit code. Keep artifacts in a local ignored
  directory, never in Git.
- Use `--network none`. If a row genuinely needs the network, treat that as a
  separate decision with explicit authorization, not as a default.
- Never use `--privileged`, never mount the Docker socket, and never mount host
  paths outside the read-only repository plus scratch space.
- Stop the row when the image is missing or the host reports memory pressure.
  Record the blocker instead of improvising a pull or a host change.

Cleanup and isolation:

- `--rm` removes the container on exit.
- `--read-only` plus a size-capped `--tmpfs /tmp` leaves no writable host state.
- No named volumes, no bind mounts of host state directories, no published
  ports.
- Verification of "no residue" means: `docker ps -a` shows no leftover row
  container, and no new images, volumes, or networks were created.

## Failure handling

- Missing image: skip the row and report `BLOCKED: image not present locally`.
- Insufficient memory: skip the row and report the measured free memory.
- Non-zero exit: record the exact command, exit code, and captured output;
  do not retry with weaker isolation.
- Unexpected host mutation or residue: stop the matrix and report it as a
  failure, not as a flake.

## Related documents

- [Proxmox operations](README.md)
- [Test matrix](test-matrix.md)
- [SSH access](access.md), for the authorized-route prerequisites only. This page
  does not authorize any host access.
