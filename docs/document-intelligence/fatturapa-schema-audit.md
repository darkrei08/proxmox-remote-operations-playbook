# FIN-01 — FatturaPA schema audit (read-only)

Date: 2026-12-13. Baseline: `dev` at `4d65945` (PR #252 merged).
Scope: audit only. No code changed by this document; the follow-up
implementation is a separate ticket (see Fixture plan).

## Official sources (fetched 2026-12-13)

| Source | URL | Fact |
|---|---|---|
| FatturaPA format documentation page | `https://www.fatturapa.gov.it/it/norme-e-regole/documentazione-fattura-elettronica/formato-fatturapa/` | Current technical specifications are **v1.7.1** (in force since 2022-10-01); ordinary schema `Schema_VFPR12`, simplified schema `Schema_VFSM10`. |
| Ordinary XSD | `https://www.fatturapa.gov.it/export/documenti/fatturapa/v1.4/Schema_VFPR12_v1.2.3.xsd` | SHA-256 `152944f6eef9f5d69ef6e955ee173b32142b00a8c1c5222fc97dfab5910e8a8c`, 68619 bytes, downloaded from `fatturapa.gov.it` on 2026-12-13. |
| XSD target namespace | (inside the XSD above) | `http://ivaservizi.agenziaentrate.gov.it/docs/xsd/fatture/v1.2` |

Schema facts extracted from that XSD (not from memory):

- Root element `FatturaElettronica` of type `FatturaElettronicaType`;
  `FatturaElettronicaBody` is `maxOccurs="unbounded"` — a file may carry
  several bodies, and only the first is not the whole document.
- `DettaglioLinee` is `maxOccurs="unbounded"` inside `DatiBeniServizi`.
- `TipoDocumentoType` enumerates `TD01, TD02, TD03, TD04, TD05, TD06,
  TD16`–`TD29` (among them `TD04` nota di credito and `TD19`).
- `RegimeFiscaleType` enumerates `RF01, RF02, RF04`–`RF20` — `RF19`
  (forfettario) is present.
- `NaturaType` enumerates `N1, N2, N2.1, N2.2, N3, N3.1`–`N3.6, N4, N5,
  N6, N6.1`–`N6.9, N7`.
- `AnagraficaType` is a **choice**: `Denominazione` **xor**
  (`Nome` + `Cognome`). A person-shaped issuer/recipient therefore has
  no `Denominazione` element at all.
- `IdFiscaleType` is the pair (`IdPaese`, `IdCodice`).
- `PrezzoUnitario` is `Amount8DecimalType`; `ImponibileImporto` in
  `DatiRiepilogo` is `Amount2DecimalType`; `AliquotaIVA` is `RateType`.
- `DatiFattureCollegate` exists (linked-document slot, e.g. for TD04).

## Current extractor conformance

Subject: `extract_xml_fields` / `_parse_xml` / `_path_text` /
`extract_p7m_payload` in `scripts/apt/pec_organizer.py` on `dev`
`4d65945`. Counts below were measured from the source on 2026-12-13.

| Capability | Verdict | Evidence |
|---|---|---|
| Hardened parse (byte cap, DOCTYPE/entity scan, element cap, `resolve_entities=False`) | PASS | `_parse_xml` raises on oversize, DOCTYPE/entity patterns, element-count overflow |
| Root gate: only `FatturaElettronica` roots yield fields | PASS | Non-FatturaPA roots return only `{"root": ...}` |
| Anchored direct-children paths (namespace-agnostic local names) | PASS | `_path_text` walks exact child paths; decoys elsewhere cannot shadow |
| `Numero`, `Data`, `TotaleDocumento`, `Causale` from `DatiGeneraliDocumento` | PASS | `wanted` map in `extract_xml_fields` |
| Counterparty names via `Denominazione` only | PARTIAL | Works for companies; individuals (`Nome`+`Cognome`) yield no name — `Nome`/`Cognome` occur 0 times in the file |
| Multi-body files | PARTIAL | `_path_text` returns the first non-empty match across all bodies; later bodies are silently ignored unless earlier fields are empty |
| P7M unwrap without trust claim | PASS (by design) | `openssl smime -verify -noverify`, labelled `SIGNATURE_UNVERIFIED`; no trust assertion is made or implied |
| `TipoDocumento` (TD01/TD04/TD19…) | ABSENT | Occurs 0 times; document kind cannot be told apart |
| `RegimeFiscale` (incl. RF19) | ABSENT | Occurs 0 times |
| `IdFiscaleIVA` / `CodiceFiscale` | ABSENT | No extraction of `IdPaese`/`IdCodice` |
| `DettaglioLinee` rows | ABSENT | Occurs 0 times |
| `DatiRiepilogo` (`AliquotaIVA`, `ImponibileImporto`, `Imposta`, `Natura`) | ABSENT | Occurs 0 times |
| `Divisa`, `DatiBollo`, `DatiPagamento`, `Allegati` | ABSENT | Occurs 0 times each |
| XSD validation against `Schema_VFPR12_v1.2.3.xsd` | ABSENT | Well-formedness + caps only; schema-invalid but well-formed XML is accepted |
| Simplified invoices (`VFSM10`) | NOT VERIFIED | No fixture or test exercises the simplified schema |

## Upstream comparison (verified 2026-12-13 via `gh` + repository clones)

| Project | License / stack | What it actually is | Verdict for this pipeline |
|---|---|---|---|
| `Truelite/python-a38` | Apache-2.0, Python (deps: `python-dateutil`, `pytz`, `asn1crypto` + stdlib; optional `lxml`, `wkhtmltopdf`, `requests`) | Declarative FatturaPA model: parse, generate, semantic validation with coded errors, HTML/PDF render, P7M via external openssl. `TD19`/`RF19` present in `consts.py`; multi-body modelled (`ModelListField`, `min_num=1`); `Anagrafica` carries `denominazione`/`nome`/`cognome` as independent nullable fields (weaker than the XSD choice). **No XSD validation.** Last release `v0.1.8` (2024-01-10), 55 stars — unmaintained for ~2 years at audit date. | **Reference only.** Complete model, but adopting it adds a stale dependency and still needs our hardened parse in front. If ever adopted, pin and wrap; not now. |
| `invoicerr-app/invoicerr` | AGPL-3.0, TypeScript app | Emission-side invoicing app. Its FatturaPA provider vendors the same official XSD (`Schema_VFPR12.xsd` v1.2.3) and is judged by it (explicitly *not* Schematron); handles TD04 credit notes and FPA12/FPR12 routing. Issue #95 (feature request) closed 2025-07-25 with a plugin system; FatturaPA landed in v2.0.0-alpha (2026-09-22 comment) generating FatturaPA 1.2.3 incl. RF19; a real SdI send was still pending at last comment (2026-10-24), keeping Italy off the hosted version. | **Reference only.** AGPL app, generation not ingestion; its vendored-XSD approach confirms the pin-the-hash pattern. |
| `devcode-it/openstamanager` | GPL-3.0, PHP/MySQL ERP | Full management ERP with `exportFE`/`importFE` FatturaElettronica plugins and SdI receipt XSL rendering. | **Reject.** Adopting an ERP to parse XML is coupling without benefit for a Paperless-side extractor. |
| `digitarenet/rastinvoice-fattura-elettronica` | EUPL-1.2, Rust/Tauri desktop app | Viewer application: XML/P7M/ZIP parsing (incl. multi-document lots), checks carrying SdI error codes, signature verification, AssoSoftware XSLT and native PDF rendering, offline. 0 stars, single maintainer, actively pushed (2026-11-16). | **Reject as dependency; logic reference.** A desktop app is not an embeddable library for this pipeline; its SdI-code checks are a useful catalogue if validation is ever added. |
| `invoice-x/invoice2data` | MIT, Python | PDF-invoice text extraction via per-layout regex templates (many OCR backends). No FatturaPA XML handling. | **Reject for FatturaPA.** Wrong category: it reads rendered PDFs, not the SdI XML. Possibly relevant later for non-FatturaPA PDF invoices (DI-03+), not here. |
| `kovidgoyal/calibre` | GPL-3.0, ebook manager | Ebook library/converter. | **Reject.** Unrelated category (negative control). |

## Recommendation (smallest change, no new dependency)

Extend the existing extractor instead of adopting a library:

1. Add to the `wanted` map: `TipoDocumento`, `RegimeFiscale`, `Divisa`,
   and counterparty `IdFiscaleIVA/IdCodice`.
2. Counterparty name: try `Denominazione`, fall back to `Nome` +
   `Cognome` joined — matching the `AnagraficaType` choice.
3. Multi-body: make the behaviour explicit — either extract from every
   body or emit a marker that the file is multi-body; never silently
   stop at the first non-empty field.
4. Keep `_parse_xml` hardening as the trust boundary; a38-style semantic
   validation or XSD validation can be layered later behind the same
   entry point. If XSD validation is added, vendor
   `Schema_VFPR12_v1.2.3.xsd` pinned by the SHA-256 above (the Invoicerr
   pattern), never fetched at runtime.

Explicitly not claimed anywhere: signature trust (extraction stays
`-noverify`), SdI transmission or receipts, AdE controls beyond the XSD.

## Fixture plan (follow-up ticket, synthetic documents only)

All fixtures synthetic, no real partita IVA / personal data:

1. Minimal valid FPR12 (TD01): every currently extracted field asserted.
2. Individual counterparty (`Nome`+`Cognome`, no `Denominazione`):
   name fallback asserted.
3. Two-body file: both bodies' numbers/totals accounted for.
4. TD19 + RF19 + `Natura` `N6.x` forfettario document: TD/RF extraction
   asserted.
5. `DettaglioLinee` + `DatiRiepilogo` totals: line/summary extraction
   asserted if added to scope.
6. Malformed cases: XXE/DOCTYPE payload, oversize payload, truncated
   XML — each must raise the existing hardened-parse errors.
7. P7M-wrapped copy of fixture 1: same fields, still labelled
   `SIGNATURE_UNVERIFIED`.

Acceptance commands for the follow-up implementation:

```sh
python3 -m pytest tests/apt/test_pec_organizer.py -q
python3 -m pytest tests/ -q   # no regressions outside apt
```

## Not verified

- Real SdI transmission, receipts (RC/NS/…) and their error semantics.
- Signature trust chain for `.xml.p7m` (only `-noverify` extraction runs).
- AdE/SdI controls beyond the published XSD.
- `VFSM10` simplified-schema extraction behaviour.
- Browser/upload behaviour of the live stack for the new fields.

## FIN-02 implementation note

`extract_xml_fields` in `scripts/apt/pec_organizer.py` now follows the
schema locations above without a new dependency (native extension of
the existing hardened parser, per the audit recommendation; no XSD
validation, no structured per-body model --- those stay FIN-03/FIN-04).
Parties are read from `FatturaElettronicaHeader` (`DatiAnagrafici/
Anagrafica/Denominazione`, falling back to `Nome` + `Cognome` joined
with a single space; keys `cedente`/`cessionario` kept), plus
`TipoDocumento`, `RegimeFiscale`, `Divisa`, and counterparty
`IdFiscaleIVA`/`CodiceFiscale` when present and non-empty. Multi-body
files keep first-body Numero/Data/TotaleDocumento/Causale for backward
compat but now carry an explicit `bodies` count (>1) in fields and
derivative text, so later bodies are visible rather than silently
dropped. Non-FatturaElettronica roots still return only `root`.

## FIN-05 format matrix note

Verified against the pinned XSDs fetched into the gitignored cache
(`Schema_VFPR12_v1.2.3.xsd`, `Schema_VFSM10v_1.0.2.xsd`); extraction
paths are namespace-agnostic anchored local names.

| Format | Root / dispatch | Flat + structured extraction |
|---|---|---|
| Ordinary FPR12/FPA12 | `FatturaElettronica`, `FormatoTrasmissioneType` = FPA12/FPR12 | Full: `TipoDocumentoType` TD01-TD06, TD16-TD29 (incl. TD04/TD17/TD19 tested), `RegimeFiscaleType` RF01/RF02/RF04-RF20 (incl. RF19 tested); per-body lines/VAT/payments/stamp/linked/attachments unchanged |
| Simplified FSM10 | `FatturaElettronicaSemplificata` (`versione="FSM10"`), `TipoDocumentoType` = TD07/TD08/TD09 only | Same flat keys where elements exist (`numero`/`data`/`tipo_documento`/`divisa`, parties, `regime_fiscale`); simplified parties are direct (`CedentePrestatore` ids/name/`RegimeFiscale`) and under `IdentificativiFiscali`/`AltriDatiIdentificativi` (customer) - no `DatiAnagrafici`/`Anagrafica` |
| P7M (ordinary or simplified) | `openssl -noverify` unwrap only | Same flat + structured model on unwrapped bytes; signature stays `SIGNATURE_UNVERIFIED`, no trust claim |

Honest gaps (simplified schema has no such elements, so nothing is
invented): no `Causale`, no `ImportoTotaleDocumento`/`TotaleDocumento`
(structured `totale_documento` is `None`), no `DatiPagamento`,
`DatiBollo`, `DettaglioLinee`, or `DatiRiepilogo`. Simplified
`DatiBeniServizi` (`Descrizione`/`Importo`/`DatiIVA{Imposta,Aliquota}`/
`Natura`) maps onto the same model: `Importo` -> `prezzo_totale`,
`DatiIVA/Aliquota` -> `aliquota_iva`, `Imposta` -> `imposta`,
`imponibile` stays `None`. Simplified `DatiFatturaRettificata`
(`NumeroFR`/`DataFR`) is not mapped into `linked_documents`.
`Allegati` are references only (`NomeAttachment`/`DescrizioneAttachment`); payloads are never decoded.

## FIN-06 PDF representation note

The PDF derivative reuses the existing deterministic
`render_pdf_derivative` (92-column wrap, paginated, no timestamps);
no new PDF engine or dependency was added. `derivative_text` now
carries, after the flat fields and `bodies_structured`, one section
per party and per body (never merged): document header, divisa,
causale, lines, VAT summary, totale, payments, stamp duty, linked
documents and attachment references. The contract is no-loss for
structured values: every non-None string scalar of the FIN-04 model
appears verbatim (test sweep; `schema_version` and the per-body
`truncated` flag are model metadata and are not rendered), and
absent values omit their segment, except VAT/linked rows which
print `-` for a missing component. The `xsd_status`/`xsd_schema` lines stay
immediately after the flat-fields block, before these sections.

Unicode limit: the renderer encodes cp1252 with replacement, so
non-WinAnsi characters (e.g. U+2192) become `?` in the PDF text
layer while `derivative_text` and the `xml_first.invoice` JSON
payload retain full Unicode. Full fidelity lives in that JSON, not
in the PDF. As before, the derivative is not authoritative: the
preserved original XML (sha256 in the header) is.
