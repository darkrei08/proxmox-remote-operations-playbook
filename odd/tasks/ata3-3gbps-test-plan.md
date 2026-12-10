# Piano del run: test a 3.0 Gbps su `ata3`

Status: piano operativo di un run singolo, 2026-12-09. Nessuna modifica permanente.
Contesto: `ata3` = `/dev/<DEV>` (host2). CRC 7570, PHY ICRC 3206, `R_ERR` device→host 3239, non-data 1829. Link limitato a 1.5 Gbps. Una lettura di 20 GB a 1.5 Gbps non ha aggiunto errori.

## Obiettivo

Portare `ata3` a 3.0 Gbps (cambio runtime, reversibile), verificare se i CRC ricompaiono sotto 20 GB di lettura, documentare l'esito, aprire una issue sul repo pubblico Aoostar e una PR di evidenza.

## Decisioni prese prima di iniziare

| # | Decisione | Motivo |
|---|---|---|
| D1 | Il test sul disco vivo lo esegue l'orchestratore, non un agente del fanout | il cambio sysfs e la lettura devono essere serializzati e ripristinati subito; una pane che muore a metà potrebbe lasciare il link a 3.0 Gbps |
| D2 | Un agente del fanout verifica i contatori in sola lettura prima e dopo | controllo indipendente dei numeri senza dargli accesso in scrittura al disco |
| D3 | Nessun reboot, nessuna persistenza (niente udev/unit) | vincolo esplicito: solo procedura documentata |
| D4 | Ripristino immediato a 1.5 Gbps se CRC o contatori PHY crescono | criterio di sicurezza del run |
| D5 | La issue si apre solo se il repo pubblico è univoco | aprire sul repo sbagliato è peggio che non aprire |
| D6 | Le mitigazioni trovate online si propongono, non si applicano | vincolo esplicito |

## Mappa agente → compito

| Agente | Compito | Se falla |
|---|---|---|
| A1 orchestratore (test) | mappa `ata3` → link sysfs, lettura limit, set 3.0 Gbps, bracketing contatori, `dd` 20 GB `iflag=direct` con `ionice -c3`, decisione e eventuale ripristino | si ripristina sempre 1.5 Gbps e si riporta |
| A2 verifier (workflow, sola lettura) | rilegge `sata_spd`, `sata_spd_limit`, CRC e contatori PHY, confronta con i valori dichiarati | si annota come non verificato |
| A3 researcher (workflow) | ricerca online di mitigazioni alternative: cavo/backplane/controller, quirk libata, casi WTR Pro | si documenta la lacuna |
| A4 documentation | documento italiano di evidenza nel repo `proxmox` con delta contatori, procedura e verdetto | titolo `NOT VERIFIED` finché mancano i dati |
| A5 issue | ricerca repo con `gh search repos`, redazione issue inglese, creazione solo su repo univoco | si riporta il candidato e ci si ferma |
| A6 PR | branch dedicato, commit del documento, push, PR collegata alla issue | si riporta il blocco |

## Sequenza (milestone verificabili)

1. Piano scritto (questo file). ✅ verificabile: file presente in `dev/`.
2. Ricerca online lanciata in parallelo (A3). Verificabile: run id.
3. Test eseguito (A1) + verifica contatori (A2). Verificabile: contatori prima/dopo stampati.
4. Decisione D4 applicata. Verificabile: valore `sata_spd_limit` finale letto.
5. Documento committato (A4). Verificabile: `git log`.
6. Issue creata (A5) o blocco riportato. Verificabile: URL.
7. PR aperta (A6). Verificabile: URL.

## Vincoli operativi

- Solo letture e test non distruttivi su `/dev/<DEV>`: nessuna scrittura sul disco.
- Nessun altro agente tocca il disco durante la misura.
- Nessun riavvio, nessuna persistenza del cambio a caldo.
- Documentazione e report in italiano; la issue pubblica in inglese.
- Nessun seriale, IP o hostname nei documenti pubblicati.
