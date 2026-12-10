# Evidenza: test a 3.0 Gbps su `ata3`

Status: misurato, 2026-12-09. Nessuna modifica permanente, nessun riavvio.
Piano del run: [ata3-3gbps-test-plan.md](../../odd/tasks/ata3-3gbps-test-plan.md).

## Obiettivo

Alzare il link di `ata3` da 1.5 a 3.0 Gbps (cambio runtime, reversibile), verificare se i CRC ricompaiono sotto 20 GB di lettura, e documentare l'esito.

## Procedura eseguita

Mappatura del link:

```
readlink -f /sys/block/sdc/device   -> .../ata3/host2/target2:0:0/2:0:0:0
link3                              -> .../ata3/link3/ata_link/link3
```

Lettura, tentativo di cambio, misura:

```
cat <link>/sata_spd        -> 1.5 Gbps
cat <link>/sata_spd_limit  -> 1.5 Gbps
echo "3.0 Gbps" > <link>/sata_spd_limit
  -> bash: .../sata_spd_limit: Permission denied   (set_rc=1)
ionice -c3 dd if=/dev/<DEV> of=/dev/null bs=1M count=20000 iflag=direct   (dd_rc=0)
```

Permessi del file: `-r--r--r-- root root` su kernel `7.0.14-30-pve`. L'attributo non è scrivibile, quindi il limite non è alzabile a runtime.

## Misure

| Contatore | Prima | Dopo i 20 GB |
|---|---|---|
| `sata_spd` | 1.5 Gbps | 1.5 Gbps |
| `sata_spd_limit` | 1.5 Gbps | 1.5 Gbps |
| `UDMA_CRC_Error_Count` | 7570 | 7570 |
| PHY ICRC | 3206 | 3206 |
| `R_ERR` device→host data FIS | 3239 | 3239 |
| `R_ERR` device→host non-data FIS | 1829 | 1829 |
| Eccezioni `ata3` nel boot | 3005 | 3005 |

## Esito

- Il test a 3.0 Gbps **non è stato eseguito**: il kernel non permette di alzare `sata_spd_limit` a runtime (attributo in sola lettura).
- La lettura di 20 GB a 1.5 Gbps **non ha aggiunto errori**: né CRC né contatori PHY.
- Non c'è stato nulla da ripristinare: il limite è rimasto 1.5 Gbps.
- Le evidenze precedenti restano valide: `SError: { RecovData UnrecovData 10B8B BadCRC }`, `Emask 0x10 (ATA bus error)`, errori solo in direzione disco→host, nessun errore media.

## Procedura del workaround (solo documentata, non applicata)

Per testare davvero 3.0 Gbps servirebbe un parametro di boot e un riavvio (richiede consenso esplicito):

1. Aggiungere `libata.force=ata3:3.0Gbps` alla command line del kernel.
2. Riavviare e verificare con `cat <link>/sata_spd`.
3. Rifare il bracketing: contatori CRC/PHY prima, 20 GB di lettura `iflag=direct`, contatori dopo.
4. Se i contatori crescono, togliere il parametro e riavviare.

Rischio: un link marginale a 3.0 Gbps può resettarsi di più, e un reset sotto I/O sul pool vivo può far sospendere il pool ZFS.

## Cosa non è stato verificato

- Se il link è stabile a 3.0 Gbps o 6.0 Gbps.
- Quale componente fisico sia il colpevole (cavo, connettore, backplane, PHY del disco, porta AHCI, alimentazione): solo lo scambio fisico lo separa.
- La mappatura baia ↔ `ata3` sul WTR Pro.

## Prossimi passi

Issue esterna aperta con le evidenze: <https://github.com/realworldtec/Aoostar-WTR/issues/1> (repo della community che documenta lo stesso chassis; collegati anche <https://github.com/OdinsEntropy/aoostar-wtr-pro-5825u-sata-passthrough-fix> e <https://github.com/mariolibro/aoostar-wtr-pro-fan-driver>).

1. Al prossimo accesso fisico: reseat dei connettori, poi scambio cavo/baia/disco con un disco noto-buono, una baia alla volta.
2. Se lo scambio è inconcludente: ticket AOOSTAR con versione CPU/BIOS, estratto dmesg, delta CRC e foto del backplane.

## Ricerca online (workflow A3, run `9544ed58`, 2026-12-09)

- `sata_spd_limit` è un attributo libata **in sola lettura**: non esiste un metodo store upstream, coerente con il `Permission denied` misurato qui. Il valore è letto solo alla configurazione/reset del link.
- Per cambiare la velocità: parametro di boot `libata.force=<port>:<gen>` (es. `3:3.0`), oppure un revalidate a runtime (`delete` del device + `scan` dell'host), che è un reset del link con I/O fermo per alcuni secondi. Il token della porta va verificato sull'host prima dell'uso.
- Su link marginale libata degrada a stadi: 3+ errori di bus in 10 min → speed down; 3+ timeout → NCQ disattivato; 8+ in 5 min → PIO; poi hard reset e link down. A valle: errori I/O nel guest e, senza ridondanza, possibile sospensione del pool ZFS.
- Mitigazioni hardware in ordine: sostituire il cavo, riposizionare il connettore del backplane, controllare temperatura di PSU e controller, aggiornare i firmware, e in ultima istanza un HBA esterno.
- Per ridurre il raggio d'azione durante un test: `noncq`, `queue_depth` 16, timeout SCSI 60 s, LPM `max_performance`.

Fonti principali: <https://docs.kernel.org/driver-api/libata.html>, <https://github.com/torvalds/linux/blob/master/drivers/ata/libata-sata.c>, <https://kernel.org/doc/html/v6.15/admin-guide/kernel-parameters.html>, <https://openzfs.github.io/openzfs-docs/Basic%20Concepts/Operations/Troubleshooting.html>.
