# SdI outcome receipts (FIN-07, #282, parent #247)

Standalone parser/correlation for PA-regime SdI outcomes:
`scripts/apt/sdi_receipts.py`. No pec_organizer integration yet
(ingestion routing is a follow-up). Reuses the FIN-02 hardened XML
parse (size/DOCTYPE/entity/element caps) imported from
`pec_organizer.py`; never raises on content problems.

Outcomes arrive as signed XML (internal `ds:Signature` XAdES).
`signature_present` records presence only, in the xmldsig namespace;
no trust or verification claim is made.

## Outcome roots and statuses

Namespace `http://www.fatturapa.gov.it/sdi/messaggi/v1.0`, one XSD
(`MessaggiTypes_v1.1.xsd`, roots carry `versione="1.0"`):

| Root | `status` | Notes |
|---|---|---|
| `RicevutaConsegna` | `delivered` | delivered to the PA recipient |
| `NotificaScarto` | `rejected_by_sdi` | failed SdI controls; `errors[]` from `ListaErrori/Errore{Codice,Descrizione}` |
| `NotificaMancataConsegna` | `delivery_impossible_temporary` | delivery temporarily impossible |
| `NotificaEsito` | `accepted_by_pa_customer` / `rejected_by_pa_customer` / `pa_customer_outcome_unknown` | child `EsitoCommittente/Esito`: EC01 accept, EC02 refusal, anything else/missing unknown |
| `AttestazioneTrasmissioneFattura` | `transmission_attested` | delivery definitively impossible; carries `HashFileOriginale` |
| `NotificaDecorrenzaTermini` | `deadline_expired_no_outcome` | term expired without PA outcome; no `DataOra*` required |
| anything else | `unsupported_root` | incl. known root in a wrong namespace |

**Never-paid rule:** no status implies payment. `paid` is never
inferred from any SdI outcome; payment evidence is a separate path.

## Correlation

- `IdentificativoSdI` (integer assigned by SdI at transmission,
  present in every outcome, kept as cleaned literal text) is THE
  key. `NomeFile` (original transmitted filename) is secondary.
- Refuted keys, never used: `IdTrasmittente`, `ProgressivoInvio`
  are not present in receipts.
- `correlate_outcome(record, transmissions)` (pure, no I/O): a
  present `identificativo_sdi` decides (1 hit matched, >1 ambiguous,
  0 unmatched; `nome_file` never rescues an id miss). `nome_file`
  is tried only when the record has no id (unique hit matches,
  multiple ambiguous). Empty/`None` keys never match.
- `Destinatario{Codice,Descrizione}` is descriptive only.

## Error contract

Malformed/oversize/DOCTYPE/XXE input yields
`{"schema_version": 1, "error": "<token>: ...", "sha256": ..., "size": ...}`
and no outcome fields (tokens: `malformed_xml`,
`xml_too_large`, `xml_doctype_or_entity_forbidden`,
`xml_too_many_elements`).

## XSD validation and licence

`validate_sdi_outcome_xsd` mirrors FIN-03 discipline: pin- and
xmldsig-hash-verified before compile, offline resolver for the
relative `xmldsig-core-schema.xsd` import, same result shape and
`not_checked` reason vocabulary. Pin (kind `sdi_messaggi`):
`MessaggiTypes_v1.1.xsd`, 14168 bytes, sha256
`6885c70b10593a42a1278fd4bb90386fa47b6c62a8557b80c71a1a0bf215ea6d`,
fetched — never vendored — via `fetch_fatturapa_schemas.py` into the
gitignored cache (AdE licence UNCLEAR, same verdict as FIN-03).

## Out of scope

- B2B/B2C regime (different namespace/roots such as
  `RicevutaScarto`): `unsupported_root`, by design.
- Signature trust verification; payment inference; pec_organizer
  ingestion routing.

## Fixture caveat

Parser fixtures omit the XSD-required `ds:Signature` (asserting
`signature_present=False`). The cache-guarded XSD test uses one
structurally valid minimal signature block (SignedInfo +
SignatureValue + KeyInfo/X509Data), verified against the pinned XSD
with lxml; it asserts structure only, never signature validity.
