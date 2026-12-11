# APT starter package (STAB-11, #213)

Status: **PREPARATION ONLY — no downstream repository created, no
fixture executed against any parser/endpoint/XSD** by this document.
It assembles the starter package that the downstream APT project
would inherit once WF-01 authorisation resolves (gate:
[apt-downstream-specification.md](apt-downstream-specification.md)
section 0, unchanged and blocking). Scope of this ticket: synthetic
fixtures and their verification only.

## 1. Starter contents (what exists today)

| Artifact | Path | State |
|---|---|---|
| Downstream specification | `docs/document-intelligence/apt-downstream-specification.md` | Draft; sections 3-9 mappings are PROPOSED synthetic proposals |
| Fixture generator | `benchmarks/generate_apt_fixtures.py` | Deterministic, seed `20261211`, stdlib only, generator `1.0.0` |
| Synthetic corpus | `benchmarks/apt-fixtures/` (6 fixtures + `manifest.json`) | Committed; every value synthetic (`example.invalid`, `SYNTH`, `http://example.invalid/apt-synthetic/...`) |
| Contract tests | `tests/benchmarks/test_apt_fixtures.py` | 5 tests, stdlib only, no network |

Fixture kinds in the corpus: synthetic PEC-style original + acceptance
+ delivery receipts with a `daticert.xml` part (unsigned by design),
one SUAP/MDA submission envelope with verified attachment hashes, one
SCIA classification sample, one entity-resolution set (SIST/CIN/CIR
synthetic records).

## 2. Verification performed for #213 (re-runnable)

```sh
python3 benchmarks/generate_apt_fixtures.py --check benchmarks/apt-fixtures/manifest.json
python3 -m unittest tests.benchmarks.test_apt_fixtures -v
```

Recorded on this host for #213: `--check` reports `checked 6 fixtures,
0 mismatches` (rc=0); the 5-test suite passes (rc=0), including
double-generation byte-identity and manifest hash verification.
Tests parse and hash fixtures in stdlib Python only — no parser,
endpoint, XSD validator or Paperless instance was executed.

## 3. Proposed downstream repository shape (NOT created)

When WF-01 resolves, the starter maps to one repository (name and
ownership are WF-01 decisions, not made here):

- `spec/` — the downstream specification (promoted from section 3-9
  proposal, not copied as decided contracts).
- `fixtures/` — the synthetic corpus + generator, seed pinned.
- `tests/` — contract tests starting from the 5 committed here.
- `README.md` — synthetic-only boundary statement (section 0 text)
  at the top, before any usage instructions.

No code beyond the generator/tests is proposed by #213. Parser, XSD,
PEC/SUAP endpoint and entity-matching work each need their own
ticket and their own authorisation check against section 0.

## 4. Stop / quarantine rules (unchanged)

- Any fixture value that singles out a real record, person, endpoint
  or SIST/CIN/CIR code: stop, quarantine, notify the operator.
- Any proposal needing a real repository/endpoint/identifier must
  cite WF-01 and name the gate unresolved until the operator decides.

## 5. Explicitly NOT RUN / NOT VERIFIED

- NOT RUN: any PEC/SUAP/SCIA parser or endpoint, XSD validation,
  Paperless consumption, signature validation (fixtures unsigned by
  design), entity-matching execution.
- NOT VERIFIED: real SUAP/MDA XSDs and envelope shapes; gestore-specific
  `daticert.xml` variants and complete header/`tipo` vocabulary; real
  SIST/CIN/CIR formats and matching rules; real SCIA class vocabulary;
  legal effects of any receipt/classification/match (all PROPOSED).
- NOT VERIFIED: WF-01 authorisation (section 0). Until it resolves,
  the specification + fixtures are the entire authorised scope.

## Verification (this document)

- Markdown relative-link check + privacy scan: see PR #213 body.
- The commands in section 2 were executed for #213; outputs are quoted
  with their exit codes in section 2.
