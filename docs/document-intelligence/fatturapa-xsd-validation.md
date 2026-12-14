# FatturaPA XSD validation (FIN-03, #274)

Offline, advisory XSD validation next to the FIN-02 field extraction.
The FIN-02 hardened stdlib parse stays the first boundary;
`scripts/apt/fatturapa_xsd.py` re-parses with lxml only for the XSD
verdict. XSD-invalid well-formed XML still yields extracted fields
and preservation: validation never blocks extraction. Signature
trust is unchanged (`SIGNATURE_UNVERIFIED`); semantic/SdI statuses
are not set here.

## Pins (fetched, never vendored)

Manifest: `scripts/apt/fatturapa_schemas.json` (next to the module).
Fetch + hash-verify into the gitignored `scripts/apt/.fatturapa-schemas/`
(or `$FATTURAPA_SCHEMAS_DIR`):

```sh
python3 scripts/apt/fetch_fatturapa_schemas.py
python3 scripts/apt/fetch_fatturapa_schemas.py --check
```

| File | URL | SHA-256 | Valid from |
|---|---|---|---|
| `Schema_VFPR12_v1.2.3.xsd` | `https://www.fatturapa.gov.it/export/documenti/fatturapa/v1.4/Schema_VFPR12_v1.2.3.xsd` | `152944f6eef9f5d69ef6e955ee173b32142b00a8c1c5222fc97dfab5910e8a8c` | in force (spec v1.4) |
| `Schema_VFPR12_v1.2.4.xsd` | `https://www.fatturapa.gov.it/export/documenti/fatturapa/v1.5/Schema_VFPR12_v1.2.4.xsd` | `0b238434b0ad24c4cfc543afd6d1adcabc5978cdeab0b4235b0bc72f748e7b31` | 2027-01-11 (spec v1.5) |
| `Schema_VFSM10v_1.0.2.xsd` | `https://www.fatturapa.gov.it/export/documenti/fatturapa/v1.4/Schema_VFSM10v_1.0.2.xsd` | `1640503a126507a4834ad730eb0b5d570585f964e52f1088ffc67cc4bfe095f9` | in force (spec v1.4) |
| `Schema_VFSM10_v1.0.3.xsd` | `https://www.fatturapa.gov.it/export/documenti/fatturapa/v1.5/Schema_VFSM10_v1.0.3.xsd` | `1935e450005087ea69dc20abe5200db7f9c2cbbb59985aae8f7552b5036f3f8c` | 2027-01-11 (spec v1.5) |
| `xmldsig-core-schema.xsd` (W3C) | `http://www.w3.org/TR/2002/REC-xmldsig-core-20020212/xmldsig-core-schema.xsd` | `35cf8197da812c85e40d57891b35c94187569ed474a2dac813ce5090dafcd35c` | 2002-02-12 |

Licence verdict: AdE redistribution licence is **UNCLEAR** (no header
in the XSDs, legal pages unreachable at probe time). Per
`licence-register.md` policy, unlicensed material is excluded until
permission, so AdE bytes are **not committed**: pin URL+hash, fetch
at install/build. The W3C xmldsig schema travels through the same
fetch mechanism for one code path. What settles it: AdE written
reuse terms for the published XSDs.

## Validator choice

lxml (BSD-3-Clause, present on Debian) with `no_network=True`,
`resolve_entities=False`, `load_dtd=False`, `huge_tree=False`, plus
a local resolver mapping the xmldsig `xs:import` to the fetched
W3C file (all four AdE XSDs fail offline compile without it). The
`xmlschema` library was the runner-up and is not adopted: extra
dependency for no gain where lxml/libxml2 already ships.

## Status separation

| Axis | Owner | Values used here |
|---|---|---|
| Well-formed | FIN-02 stdlib parse; `wellformed` in the XSD record | `true`/`false` (false only malformed/oversize) |
| XSD structural | FIN-03 | `valid` \| `invalid` \| `not_checked` \| `unsupported_root` |
| Signature trust | unchanged | `SIGNATURE_UNVERIFIED` |
| SdI/semantic | out of scope (#274) | keys absent |

`not_checked` reasons are explicit, never a silent pass:
`lxml_unavailable`, `schema_unavailable`, `schema_hash_mismatch`,
`malformed_xml`, `xml_too_large`, `schema_compile_error`.

## Dispatch and the Jan-2027 swap

Dispatch key is (root localname, namespace): ordinary
`FatturaElettronica` in `.../xsd/fatture/v1.2`, simplified
`FatturaElettronicaSemplificata` in `.../xsd/fatture/v1.0`. Both
ordinary versions share that namespace, so the `versione` attribute
cannot distinguish 1.2.3 from 1.2.4: the in-force pin is primary;
on `invalid` the next pin is tried when its file is present locally,
and `schema_file` records the pin that actually validated (primary
pin + its errors when neither passes). The Jan-2027 v1.5 swap is
therefore config-only: reorder/refresh pins in the manifest and
refetch; no code change. Simplified roots get an XSD verdict only;
simplified field extraction stays FIN-05.

## Not verified

AdE redistribution licence (above); libxml2 XSD completeness beyond
the four pinned schemas; behaviour of pre-2027 documents against
the v1.5 pins beyond the try-primary-then-next rule.
