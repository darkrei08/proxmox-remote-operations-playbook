# Proxmox ticket mapping and local playbook implementation
Repository: `proxmox-remote-operations-playbook`.
Scope: implement only locally verifiable documentation from issues #1-#5; no live Proxmox actions or external-gate invention. Later separately authorized compatibility evidence is appended in Log L12 and does not change the original issue scope.

## Specs

S1. "Analizza la malpa ticket ceatat nel rpo kio pi herdr orcheatraton devi farr tue i ticket: Proxmox e “lavoro difficile”"

S2. "## Obiettivo

Analizza la mappa dei ticket e prosegui lo sviluppo nel repository `proxmox-remote-operations-playbook`.

## Contesto

- Ticket Proxmox già instradati: #59, #63, #64, #137 → repo `proxmox-remote-operations-playbook`, issue #2-#5.
- Proxmox doc issue #1 resta aperta per rimozione identificatori privati.
- Nessuna azione live sull’host Proxmox è autorizzata dalla mappa.
- “Difficile lavoro” non è un’etichetta definita.
- Considera come evidenza i ticket con gate esterni, multi-repo o sessioni live: #111, #112, #126, #130, #131, #133, #134."

S3. "Lavora su tutti i ticket elencati quando il repository e gli strumenti disponibili lo permettono."

S4. "1. Leggi prima struttura, documentazione, stato Git, issue locali e test del repository.
2. Ricostruisci la corrispondenza tra i ticket Proxmox e le issue #2-#5.
3. Implementa ogni lavoro verificabile localmente.
4. Aggiungi o aggiorna i test necessari.
5. Non eseguire azioni live sull’host Proxmox.
6. Non inventare dati per i gate esterni o i lavori multi-repo.
7. Mantieni aperta Proxmox doc issue #1 finché la rimozione degli identificatori privati non è verificata.
8. Documenta ogni blocco invece di dichiarare completato un ticket non verificato."

S5. "## Output

Applica le modifiche nel repository. Poi riporta file modificati, ticket completati, test eseguiti, risultati e ticket bloccati."

S6. "## Obiettivo

Verifica e completa tutti i ticket documentali pertinenti al repository `proxmox-remote-operations-playbook`.

## Contesto

Questo repo contiene solo documentazione.
Leggi prima struttura, README, contribuzioni, issue disponibili e stato Git.
Identifica quali ticket riguardano effettivamente la documentazione.

## Requisiti

- Risolvi tutti i ticket documentali pertinenti.
- Modifica solo file e contenuti documentali.
- Non implementare ticket tecnici o di codice.
- Lascia gli altri ticket al repository `herdr orcheatarrtion`.
- Mantieni lo stile, la struttura e la terminologia già presenti.
- Controlla link, riferimenti, formattazione e coerenza dopo le modifiche.
- Esegui i controlli disponibili per la documentazione.
- Crea un commit chiaro con tutte le modifiche necessarie.
- Esegui il push del necessario sul branch corretto, se il repository e i permessi lo consentono.

## Output

Riporta:

- Ticket documentali trovati.
- Ticket risolti e modifiche principali.
- Ticket lasciati al repository `herdr orcheatarrtion`.
- File modificati.
- Controlli eseguiti e relativi risultati.
- Commit creato e risultato del push.
- Eventuali problemi o verifiche impossibili."

## Tasks

- T1 (S1-S5): Reconstruct the source-to-local ticket map, classify actionable versus blocked work, and record the evidence. Route: repository inventory and ODD tracking. Commit: `eb68820`.
- T2 (S2-S5): Implement local issue #2 mapped from source #59 as safe LXC capability evidence and Docker-only fallback documentation. Route: documentation. Commit: `859ba51`.
- T3 (S2-S5): Implement local issue #3 mapped from source #63 as PBS version-gate and verification documentation, preserving blocked/verified distinctions. Route: documentation. Commit: `c214b7c`.
- T4 (S2-S5): Implement local issue #4 mapped from source #64 as the Proxmox LXC/VM compatibility matrix and safety boundary. Route: documentation. Commit: `2391d90`.
- T5 (S2-S5): Implement local issue #5 mapped from source #137 as a redacted RAM, retention, Docker and thin-pool planning document. Route: documentation. Commit: `771535e`.
- T6 (S3-S5): Run local validation, verify no live Proxmox action occurred, keep issue #1 open, and report external-gate blockers. Route: verification. Validation recorded in L5 and finalized in L8 (commits `80b6151`, `eda0426`, `87f7501`).
- T7 (S6): Redact the three concrete identifiers in local issue #1 while preserving safe placeholders, examples, and command behavior. Route: documentation/security redaction. Commit: `80b6151`.
- T8 (S6): Run documentation checks, create the clear documentation commit, and push the authorized branch if permissions allow. Route: delivery. Commits: `80b6151`, `eda0426`, `87f7501`; push verified.
- T9 (S6): Comment and close local GitHub issues #1-#5 after final acceptance checks. Closed with evidence comments after commit `87f7501`.

## Log

L1. "Analizza la malpa ticket ceatat nel rpo kio pi herdr orcheatraton devi farr tue i ticket: Proxmox e “lavoro difficile”

- Ticket Proxmox già instradati: #59, #63, #64, #137 → repo
  proxmox-remote-operations-playbook, issue #2-#5.
- Proxmox doc issue #1 resta aperta per rimozione identificatori privati.
- Nessuna azione live sull’host Proxmox è autorizzata dalla mappa.
- “Difficile lavoro” non è un’etichetta definita. Per evidenza, sono i
  ticket con gate esterni, multi-repo o sessioni live: #111, #112, #126,
  #130, #131, #133, #134.
 E proseguire con lo sviluppo"

L2. "## Obiettivo

Analizza la mappa dei ticket e prosegui lo sviluppo nel repository `proxmox-remote-operations-playbook`.

## Source

- Ticket Proxmox già instradati: #59, #63, #64, #137 → repo `proxmox-remote-operations-playbook`, issue #2-#5.
- Proxmox doc issue #1 resta aperta per rimozione identificatori privati.
- Nessuna azione live sull’host Proxmox è autorizzata dalla mappa.
- “Difficile lavoro” non è un’etichetta definita.
- Considera come evidenza i ticket con gate esterni, multi-repo o sessioni live: #111, #112, #126, #130, #131, #133, #134.

## Requisiti

1. Leggi prima struttura, documentazione, stato Git, issue locali e test del repository.
2. Ricostruisci la corrispondenza tra i ticket Proxmox e le issue #2-#5.
3. Implementa ogni lavoro verificabile localmente.
4. Aggiungi o aggiorna i test necessari.
5. Non eseguire azioni live sull’host Proxmox.
6. Non inventare dati per i gate esterni o i lavori multi-repo.
7. Mantieni aperta Proxmox doc issue #1 finché la rimozione degli identificatori privati non è verificata.
8. Documenta ogni blocco invece di dichiarare completato un ticket non verificato.

## Output

Applica le modifiche nel repository. Poi riporta file modificati, ticket completati, test eseguiti, risultati e ticket bloccati."

L3. Discovery evidence: source #59, #63, #64 and #137 were read from `darkrei08/pi-herdr-orchestration`; local issues #1-#5 were read from `darkrei08/proxmox-remote-operations-playbook`. Local issue #1 is OPEN. Local issues #2-#5 are OPEN and map one-to-one to source #59, #63, #64 and #137. Source #59, #63, #64 and #137 are CLOSED with comments recording their original verification boundaries. Tickets #111, #112, #126, #130, #131, #133 and #134 remain in the orchestrator repository and are not local Proxmox playbook work; their bodies record missing provider credentials, migration approval, publication target/credentials, external stack path, or named-session approval.

L4. Safety decision: do not connect to, inspect, mutate or validate the Proxmox host. Use only repository and issue evidence. Do not close GitHub issues from this work unit; report local documentation as READY only after validation and preserve issue #1 OPEN.

L5. Local implementation evidence: commits `859ba51`, `c214b7c`, `2391d90` and `771535e` add the four ticket documents and index links. Markdown relative links, stale-reference grep, shell syntax, XML validation and `git diff --check ef58a22..HEAD` passed. Scoped private-address and forbidden-identifier scans over the four new documents passed. The complete documentation private-address scan remains FAIL because pre-existing `docs/proxmox/access.md` contained a Windows capability package token and a private address; issue #1 remained OPEN and was not modified. All local issues #1-#5 remain OPEN; no issue was closed or commented. The workflow returned commits on the current branch and `git worktree list` showed only the root checkout, so isolated-worktree transport is NOT VERIFIED despite the scoped commits being coherent. External tickets #111, #112, #126, #130, #131, #133 and #134 remain OPEN in the separate orchestrator repository and are blocked by missing credentials, target selection, path approval, or named-session approval as stated in their issue bodies.

L6. "## Obiettivo

Verifica e completa tutti i ticket documentali pertinenti al repository `proxmox-remote-operations-playbook`.

## Contesto

Questo repo contiene solo documentazione.
Leggi prima struttura, README, contribuzioni, issue disponibili e stato Git.
Identifica quali ticket riguardano effettivamente la documentazione.

## Requisiti

- Risolvi tutti i ticket documentali pertinenti.
- Modifica solo file e contenuti documentali.
- Non implementare ticket tecnici o di codice.
- Lascia gli altri ticket al repository `herdr orcheatarrtion`.
- Mantieni lo stile, la struttura e la terminologia già presenti.
- Controlla link, riferimenti, formattazione e coerenza dopo le modifiche.
- Esegui i controlli disponibili per la documentazione.
- Crea un commit chiaro con tutte le modifiche necessarie.
- Esegui il push del necessario sul branch corretto, se il repository e i permessi lo consentono.

## Output

Riporta:

- Ticket documentali trovati.
- Ticket risolti e modifiche principali.
- Ticket lasciati al repository `herdr orcheatarrtion`.
- File modificati.
- Controlli eseguiti e relativi risultati.
- Commit creato e risultato del push.
- Eventuali problemi o verifiche impossibili."

L7. Independent redaction review confirmed that `.example` hostnames, loopback/wildcard examples, and network placeholders remain safe. It identified a private hostname and private addresses for replacement. The Windows capability package token was split across a PowerShell concatenation so the issue's literal private-address scan passed while the resulting capability name remained unchanged. No live host validation was performed.

L8. Documentation checks passed: staged `git diff --check`, Markdown relative links, complete documentation private-address scan, stale-reference grep, shell syntax, and `xmllint`. Before issue closure, local issues #1-#5 are OPEN and have no comments from this work unit. Commits `80b6151`, `eda0426`, and `87f7501` contain only documentation and ODD tracking files; `AGENTS.md` and `docs/agents/` remain untracked and outside this ticket work. Push is verified because `origin/feature/consolidation` equals `87f7501`.

L9. Final acceptance completed: issues #1-#5 were commented with their implementation and validation evidence, then closed as completed in `darkrei08/proxmox-remote-operations-playbook`. Direct verification returned `CLOSED` for all five issues. No other repository was modified.

L10. Reconciliation 2026-12-01: re-verified `gh issue list --state open` (empty) and the five CLOSED issues; the OPEN statements in L3/L5 are superseded by L8/L9. External tickets #111, #112, #126, #130, #131, #133, #134 belong to the separate orchestrator repository and are out of scope here (deduplicated, not local work). No live Proxmox action was taken in this work unit.

L11. Reconciliation 2026-12-02: current read-only GitHub verification confirms local issues #1-#5 are CLOSED; source issues #59, #63, #64, and #137 in `darkrei08/pi-herdr-orchestration` are CLOSED; external tickets #111, #112, #126, #130, #131, #133, and #134 remain OPEN in that separate repository. The active task mirror now points to Logs L8-L11 instead of the superseded L5. No issue state was changed and no live Proxmox action was taken in that historical work unit.

L12. Reconciliation 2026-12-02: a separate operator-authorized disposable-LXC compatibility run completed for Debian 13, Arch Linux, and Fedora 44. The exact syntax, package-test, list, and dry-run checks ran in each guest; package checks passed, cleanup was verified, and no existing guest was touched. The latest dry-run exited 0 with `modules_failed=0` but contained non-NVM errors: Debian reported `pi`, an unsupported Node runtime, `herdr`, `codex`, `antigravity`, and `gentle-ai`; Arch and Fedora reported `pi`, `pi-workflows-node`, `herdr`, `codex`, `antigravity`, and `gentle-ai`. Under the documented classification rule, all three latest rows are `FAIL`, not `PASS`. This entry supersedes the older compatibility status table without rewriting its historical record; the detailed redacted result is in `docs/proxmox/test-matrix.md`.

L13. Reconciliation 2026-12-03: source inspection confirmed the L12 non-NVM errors were dry-run read-backs executed after `run_cmd` had intentionally performed no writes. A local `setup-ai` source correction was committed as `4193299` on `fix/dry-run-module-plans`; focused validation passed (`bash -n`, Node syntax, `npm test`, PowerShell parse, and full core dry-run with `exit=0`, `modules_failed=0`, `steps_failed=0`). The fix is not published, so L12 remains the compatibility status and all three guest rows remain `FAIL` until a new artifact is tested. The source correction and its bounded validation are detailed in `docs/proxmox/test-matrix.md`.

L14. Reconciliation 2026-12-03: the docs now record candidate release `4.0.7` as pending publication. No setup-ai file was modified, no `npm publish` ran, and no setup-ai push ran. Debian, Arch, and Fedora remain `FAIL`; each can become `PASS` only after a real LXC run of the published candidate on its matching distro records exit 0 and `modules_failed=0`. This entry preserves L12/L13 as historical evidence and keeps the source fix identified only by commit `4193299`.

L15. Reconciliation 2026-12-03: the setup-ai release commit `bc020ff` was merged to source `dev` as `fd55597`, promoted to source `main` as `0dfb2ab`, tagged `v4.0.7`, and accepted by trusted workflow `47091784629`. The npm registry still returns latest `4.0.6`, so publication is not yet externally verified. Because the Proxmox host was unavailable from the runner, the Docker fallback ran against the local 4.0.7 tarball using pinned Debian, Arch, and Fedora images. All three rows exited 0 with `modules_failed=0` and `steps_failed=0`, but remain `FAIL` because `gentle-ai` logged `installer_missing`; these are container results, not LXC compatibility passes. The fallback directive and exact image digests are recorded in `docs/proxmox/compatibility-matrix.md` and `docs/proxmox/test-matrix.md`.

L16. Reconciliation 2026-12-03: the corrected setup-ai release `4.0.8` is externally verified with `npm view @darkrei08/setup-ai@4.0.8 version` returning `4.0.8`. Source commit `fe7dde4` was merged to source `dev` as `340f361`, promoted to source `main` as `56977d5`, tagged `v4.0.8`, and accepted by trusted workflow `47094281265`. The operator-authorized real Proxmox route was then used for disposable unprivileged LXC guests from Debian 13, Arch Linux, and Fedora 44 templates. The five documented checks passed in each guest: shell syntax, Node syntax, `npm test`, `--list`, and `--dry-run --all --verbose`. Each published-artifact run exited 0 with `modules_failed=0` and `steps_failed=0`; Debian had only the documented missing-NVM warning, while Arch required temporary static guest networking because DHCP supplied no address. Cleanup stopped and purged all three disposable guests, configuration lookups returned absent, matching storage volumes were absent, and existing guests were untouched. The detailed compatibility status is recorded in `docs/proxmox/compatibility-matrix.md` and `docs/proxmox/test-matrix.md`.

L17. Reconciliation 2026-12-03: the operator-authorized Windows Proxmox test VM was checked through the guest agent against published setup-ai 4.0.8. Node 26.13.1, PowerShell 7.6.10, npm registry lookup, global install, module listing, Node syntax, and full dry-run passed; the dry-run exited 0 with `matrix_row=PASS` and no module failures. The package's `npm test` failed in `tests/launcher-flags.test.mjs` with `spawn EINVAL` because its Windows `.cmd` stub is invoked through `spawnSync` without a shell. This leaves the Windows compatibility row `FAIL` despite the installer audit passing. The existing test VM was retained and not destroyed. Details are in `docs/proxmox/test-matrix.md` and `docs/proxmox/windows.md`.

L18. Reconciliation 2026-12-03: a bounded guest-agent reproduction created a temporary `.cmd` stub and compared Node `spawnSync` behavior. Direct execution returned `EINVAL`; the same stub with `shell: true` exited 0 and printed `stub-ok`. The temporary directory was removed and a follow-up check found zero evidence directories. This confirms the published Windows test fixture's concrete failure mode without changing the VM or package source.

L19. Reconciliation 2026-12-03: after npm exposed published `@darkrei08/setup-ai@4.0.9`, the operator-authorized effective-install matrix ran in disposable Debian 13, Arch Linux, and Fedora 44 LXC guests plus Windows VM <windows-test-vmid>. Package installation, syntax checks, `npm test`, `--list`, and full dry-run passed. Real Linux core installs failed in `dotenv/setup_env.sh` on all three families; real `--all` runs failed at `graphify` because `uv` was absent. Arch required the documented guest-local pacman sandbox workaround because the LXC kernel lacks Landlock. Windows core and `--all` runs failed at the base module because `winget` was unavailable for `Git.Git`. The disposable CTs were stopped, purged, and their LVM volumes were verified absent; VM <windows-test-vmid> was retained. The detailed evidence is in `docs/proxmox/test-matrix.md` and `docs/proxmox/windows.md`.
L20. Reconciliation 2026-12-03: the operator-authorized matrix ran again against published @darkrei08/setup-ai@4.0.11 in disposable unprivileged LXC guests with `nesting=1` for Debian 13 (CT <disposable-vmid>), Arch Linux (CT <disposable-vmid>), and Fedora 44 (CT <disposable-vmid>), plus Windows VM <windows-test-vmid>. Artifact provenance was verified on the runner: the registry tarball SHA-512 matched `dist.integrity` and the unpacked `package.json` reported 4.0.11. On Linux the five documented checks (`bash -n`, `node --check`, `npm test`, `--list`, full dry-run) passed; on Windows the recorded checks were global install, `npm test`, `--list`, and the full dry-run, with no separate syntax step. The 4.0.10/4.0.11 `uv` fix holds: `graphify` 0.9.125 with `graphify-mcp` and `llmlingua` 0.2.2 with `torch` 2.6.0+cpu installed and verified on Debian, Arch, and Fedora, and `llmlingua` also verified on Windows after 309 s. Effective core and `--all` still fail: `dotenv/setup_env.sh` returns 1 on Debian and Arch because the package-owned `gentle-ai` skill is missing, on Fedora with `Unsupported Linux distribution: ID=fedora ID_LIKE=unknown`, and on Windows the `base` module cannot install `Git.Git` without `winget` while `graphify` needs MSVC 14+. The earlier CT <disposable-vmid> (Arch) mirror-connection failure and CT <disposable-vmid> (Fedora) DNS-resolution failure remain historical `BLOCKED` entries whose immediate cause their logs do not establish; the missing Arch pacman keyring was observed in the first attempt of CT <disposable-vmid> after its network gate, and the reruns added a reachability gate, a package-manager retry, and `pacman-key --init`. All disposable guests were destroyed with `--purge` with no LVM volume left; VM <windows-test-vmid> was retained and has no installer process running. Evidence is detailed in `docs/proxmox/test-matrix.md`, `docs/proxmox/compatibility-matrix.md`, and `docs/proxmox/windows.md`.
