# Proxmox ticket mapping and local playbook implementation
Repository: `proxmox-remote-operations-playbook`.
Scope: implement only locally verifiable documentation from issues #2-#5; no live Proxmox actions or external-gate invention.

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

## Tasks

- T1 (S1-S5): Reconstruct the source-to-local ticket map, classify actionable versus blocked work, and record the evidence. Route: repository inventory and ODD tracking. Commit: `eb68820`.
- T2 (S2-S5): Implement local issue #2 mapped from source #59 as safe LXC capability evidence and Docker-only fallback documentation. Route: documentation. Commit: `859ba51`.
- T3 (S2-S5): Implement local issue #3 mapped from source #63 as PBS version-gate and verification documentation, preserving blocked/verified distinctions. Route: documentation. Commit: `c214b7c`.
- T4 (S2-S5): Implement local issue #4 mapped from source #64 as the Proxmox LXC/VM compatibility matrix and safety boundary. Route: documentation. Commit: `2391d90`.
- T5 (S2-S5): Implement local issue #5 mapped from source #137 as a redacted RAM, retention, Docker and thin-pool planning document. Route: documentation. Commit: `771535e`.
- T6 (S3-S5): Run local validation, verify no live Proxmox action occurred, keep issue #1 open, and report external-gate blockers. Route: verification. Commit: pending; final validation recorded in L5.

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

L5. Local implementation evidence: commits `859ba51`, `c214b7c`, `2391d90` and `771535e` add the four ticket documents and index links. Markdown relative links, stale-reference grep, shell syntax, XML validation and `git diff --check ef58a22..HEAD` passed. Scoped private-address and forbidden-identifier scans over the four new documents passed. The complete documentation private-address scan remains FAIL because pre-existing `docs/proxmox/access.md` contains `0.0.1.0` in a Windows capability package name and `192.168.87.2`; issue #1 remains OPEN and was not modified. All local issues #1-#5 remain OPEN; no issue was closed or commented. The workflow returned commits on the current branch and `git worktree list` showed only the root checkout, so isolated-worktree transport is NOT VERIFIED despite the scoped commits being coherent. External tickets #111, #112, #126, #130, #131, #133 and #134 remain OPEN in the separate orchestrator repository and are blocked by missing credentials, target selection, path approval, or named-session approval as stated in their issue bodies.
