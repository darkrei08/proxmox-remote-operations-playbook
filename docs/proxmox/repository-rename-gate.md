# Repository rename gate: `proxmox-remote-operations-playbook` to `homelab`

Ticket: GitHub issue #39 (Wayfinder HL-00). Status: inventory only. The rename
was NOT executed and no git operation was run.

## Bottom line

The old name is embedded in the GitHub remote, one main clone, three Herdr
worktrees, ten Pi workflow worktrees, six Pi session directories (19 sessions),
two Pi workflow project directories, and Engram memory. Two live Pi agents and
one dirty worktree currently depend on the old paths. The destination
`<operator-repo-root>/homelab` does not exist. This is not a case-only rename, so
the two-step rename trick is not needed.

## Inventory

| Group | Paths | Name | Sharing | Active dependency |
|---|---|---|---|---|
| GitHub remote identity | `github.com/darkrei08/proxmox-remote-operations-playbook` | old | shared by every clone | public repo; `darkrei08/homelab` currently returns 404 (name free) |
| Local git topology | `<operator-repo-root>/proxmox-remote-operations-playbook` (main clone, clean, `main == origin/main`, `.git` 4.9M) + 3 Herdr worktrees under `<herdr-worktrees>/proxmox-remote-operations-playbook/` + 10 Pi workflow worktrees under `<pi-workflows>/projects/brave-river-de40-24c27d3216fa/...` and `dev-a931029a1180/...` | old | one shared `.git` for all worktrees | live Pi agents in `brave-river-de40` and `worktree-reactive-thinker`; that worktree is dirty (5 changes); a bash process in the main clone; this session runs in a workflow worktree |
| Pi session / workflow state | 6 session dirs `<pi-sessions>/--root-...-proxmox-remote-operations-playbook--*` (19 sessions) + project dirs `<pi-workflows>/projects/proxmox-remote-operations-playbook-43f01d5513e8` and `brave-river-de40-24c27d3216fa` | old | identity is keyed by path/hash | historical only |
| Engram memory | project `proxmox-remote-operations-playbook` (65 observations, 91 sessions, 238 prompts) + `woktree` (16 observations) | old | derived from `git_remote` | historical only |
| In-repo / tooling refs | tracked docs files, 25 lines at the last count (9 files, this one included) (`docs/proxmox/*.md`, `odd/tasks/proxmox-ticket-mapping.md`) + `<herdr-worktrees>/.../dev/.fast/job-profile.json` | old | isolated | none right now |

## References: what happens to each

- **Follows automatically:** GitHub redirects after the remote rename; git
  worktree links after `git worktree repair`; new Pi sessions and workflow
  projects keyed by the new path; a new Engram project derived from the new
  remote.
- **Breaks unless updated:** worktree `.git` pointers (all point into the old
  `.git/worktrees`), absolute paths in `.fast/job-profile.json`, running agents
  whose cwd is inside the old tree, Pi resume keyed by the old cwd.
- **Needs explicit update:** `origin` URL, the tracked docs files, Herdr
  workspace/session records that reopen the old path.
- **Must not be touched:** the 19 historical Pi session transcripts, old Pi
  workflow project dirs, and Engram observations under the old project. They
  are records, not configuration.
- **Kept on purpose:** old Engram project and old session/workflow dirs as
  history. Continuity is a decision, not an automatic migration.

## Rename plan (ordered, for a later authorized run)

1. **Drain and clean:** wait for the live Pi agents to exit; commit or stash the
   5 changes in `worktree-reactive-thinker`. Nothing can move while an agent cwd
   is inside the tree.
2. **Rename the identity:** after explicit authorization (this run does not
   change remote settings), rename GitHub to `homelab`, then
   `mv <operator-repo-root>/proxmox-remote-operations-playbook <operator-repo-root>/homelab`,
   `git remote set-url origin https://github.com/darkrei08/homelab.git`, and
   `git fetch origin`.
3. **Repair git topology:** prune the 10 run-scoped Pi workflow worktrees, run
   `git worktree repair <path>` for each surviving worktree, then reopen Herdr
   from the new path and remove the old Herdr worktree base entries.
4. **Update text refs:** recount (`git grep -c proxmox-remote-operations-playbook`),
   edit the tracked docs files and regenerate the
   `.fast` profile. Commit normally.
5. **Decide continuity and verify:** choose whether to accept a fresh
   Pi/Engram identity or bridge the old project (Engram has no rename API), then
   run the post-checks. Cutover is roughly 15-20 minutes once agents are
   stopped; continuity decisions add 10-30 minutes.

## Post-check plan

1. `git -C <operator-repo-root>/homelab status --short --branch` is clean and in
   sync with `origin/main`.
2. `git -C ... worktree list --porcelain` shows only new paths; `git remote -v`
   shows `homelab`.
3. `gh repo view darkrei08/homelab` resolves and the old URL redirects.
4. No process cwd remains under the old path; `grep -rl` outside history dirs
   finds only intentional history.
5. A fresh Pi session lands in the new session dir and `mem_current_project`
   returns `homelab`.

## Unresolved items

1. GitHub rename authorization and timing (remote setting, out of scope here).
2. Dirty `worktree-reactive-thinker`: commit, stash, or discard the 5 changes?
3. Engram identity: keep the old project as history, or bridge/migrate it (no
   rename API)?
4. Pi session/workflow continuity: accept a fresh identity, or migrate the
   state directories?
5. Herdr worktree base: move the old base dir, or let a new `homelab` base be
   created and repair/remove the old worktrees?

## Evidence

- PASS: name availability (`darkrei08/homelab` returns 404), local
  topology, tracked text references, Engram project counts, destination
  absence.
- Plan, not executed: the ordered rename plan and the post-check plan.
- NOT RUN: the rename itself, `git worktree repair`, and any Pi/Engram identity
  migration.
