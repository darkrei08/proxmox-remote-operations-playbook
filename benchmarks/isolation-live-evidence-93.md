# #93 live-native refusal tests (Tests 5, 6, 8) - separate runs

Date: 2026-12-11. Branch: `fix/live-native-93` (from `origin/dev`
`66bd382c98bd18a4fe719880fb9838ddbde8bb95`). Figure class: **measured
this run** unless a row says "inherited". Each test below is a separate
run/section with its own exit codes. Disposable stacks only (temp copies
of `stacks/paperless/`, digest-pinned Paperless-ngx 3.5.1 / postgres:16 /
redis:7, generated secrets never printed, synthetic txt only), teardown
verified after every stack (`down -v` exit 0; no containers/volumes/
networks left; ports free).

Operator decisions already recorded on #93 (2026-12-11, quoted):

> test 5 scope = connector-level evidence accepted (native live
> embedder+pgvector NOT VERIFIED, not in native stack); test 6
> guard-as-control YES (same reframing as #92: documented fresh-target
> path, direct importer bypass remains possible by an operator with
> shell); test 8 profile-scoped YES (offline profile internal:true is
> the proven scope; generic profile egress open by design)

Static/config parts are rerunnable:
`python3 benchmarks/isolation_live_check.py` (no network, no containers).

## Test 5 live - embedding boundary inside the native stack

Run: separate script, project `paperless-live93t5`, port 18091.
A first attempt was discarded (superseded, not used for the verdict:
`createsuperuser` exit 1, "You must use --email with --noinput", so no
token/document was obtained; stack torn down exit 0). The run below is
the coherent rerun with `DJANGO_SUPERUSER_EMAIL` set.

Commands (from the webserver container, i.e. inside the stack network
namespace; `docker compose -p paperless-live93t5 -f compose.yaml
-f compose.live93.yaml exec -T webserver ...`):

| Step | Command | Exit | Key output |
|---|---|---|---|
| up | `docker compose up -d` | 0 | network/volumes/containers created |
| boot | `curl http://localhost:18091/accounts/login/` (poll) | HTTP 200, poll 38 | login up |
| superuser | `manage.py createsuperuser --noinput` (email env set) | 0 | "Superuser created successfully." |
| token | `POST /api/token/` | token length 41 | token obtained (never printed) |
| consume | synthetic `marker-live93t5.txt` (marker `MK93T5-embed-boundary`) into `consume/`; `GET /api/documents/?search=MK93T5` | count **1**, poll 5 | doc id 1, content contains the marker, checksum `8e05e7e7...` - document consumed with no embedding step in the path |
| probe | `getent hosts embedder` | **2** | no output (no such service) |
| probe | `getent hosts pgvector` | **2** | no output (no such service) |
| probe | `curl -m 5 -X POST http://embedder:8080/v1/embeddings` | **28**, HTTP 000 | `curl: (28) Resolving timed out after 5000 milliseconds` |
| probe | `curl -m 5 http://pgvector:5432/` | **28**, HTTP 000 | resolving timed out after 5000 ms |
| probe | `curl -m 5 -X POST http://ollama:11434/api/embeddings` | **28**, HTTP 000 | resolving timed out after 5000 ms |
| probe | python3 `socket.gethostbyname` for embedder/pgvector/ollama | 0 (script) | each: `FAIL gaierror [Errno -2] Name or service not known` |
| probe | `printenv \| grep -iE 'embed\|pgvector\|openai\|azure\|bedrock\|aws_\|google_cloud\|vision'` in webserver | no matches | no provider/embedding env configured in the container |
| probe | psql in db: `pg_extension WHERE extname='vector'`; `information_schema.columns WHERE column_name ILIKE '%embed%'` | 0 | `ext_vector=0`; the only embed-named columns are Paperless 3.5.1 config columns `paperless_applicationconfiguration.llm_embedding_{chunk_size,backend,model,endpoint,api_key}` (values deliberately not read - one is an api-key column) |
| teardown | `docker compose down -v` | 0 | containers/volumes/networks after: none; port 18091 free |

Verdict: **PASS-refused** for the native in-stack boundary
(embedder/pgvector/ollama do not exist and do not resolve from inside
the stack, HTTP 000 on every attempt, no `vector` extension, and the
synthetic document was consumed normally with content but no embedding
service in the path). Sub-verdict unchanged: a live embedder+pgvector
deployment is **NOT VERIFIED** (scoped out by the operator decision
quoted above). An external provider endpoint was NOT attempted from
this generic-profile stack (egress is open by design there, see Test 8;
no such refusal is claimed).

### Test 5 connector-level (backend repo, separate run)

Rearranged as its own run, in `/root/git/personale/pi.dev/second-brain-backend`:

```bash
node --test test/connectors/paperless.test.js
```

Exit **0**: 17 tests, 17 pass, 0 fail (~870 ms). The boundary case is
subtest 9b: "embedding-boundary retrieval (predicate-only
queryDocuments; no connector vector search): identical vectors never
cross personal/institutional boundary" - identical vectors (cosine 1.0)
stay in their own boundary, segment sets disjoint, predicate-only
queries return only same-boundary segments.

Verdict: **PASS-refused** at connector level (measured this run, other
repo). Combined Test 5 verdict per operator scope: PASS-refused
(native in-stack + connector); live embedder+pgvector path NOT VERIFIED.

## Test 8 live - container egress attempt, generic vs offline profile

Separate sub-runs (own stacks, torn down between them), probe from
inside the webserver in both cases:
`curl -m 15 -sS -o /dev/null -w 'HTTP %{http_code}' https://example.com`

### Test 8 generic profile (project `paperless-live93t8g`, port 18092)

| Command | Exit | Key output |
|---|---|---|
| `docker compose up -d` (base compose + live93 rename override) | 0 | up |
| `curl http://localhost:18092/accounts/login/` (poll) | HTTP 200, poll 40 | login up |
| probe above, inside webserver | **0**, **HTTP 200** | egress succeeded |
| `docker compose down -v` | 0 | no containers/volumes/networks after; port 18092 free |

Verdict (generic): **FAIL-observed** - the generic profile has open
egress by design; no network-level provider refusal exists on this
profile. Recorded as observed, per the operator decision (profile-scoped).

### Test 8 offline profile (project `paperless-live93t8o`, `compose.offline.yaml`)

| Command | Exit | Key output |
|---|---|---|
| `docker compose -f compose.yaml -f compose.live93.yaml -f compose.offline.yaml up -d` | 0 | default network `internal: true` |
| inside-container `curl http://localhost:8000/accounts/login/` (poll; published port does not materialise under `internal: true`) | HTTP 200, poll 32 | login up inside |
| probe above, inside webserver | **6**, **HTTP 000** | `curl: (6) Could not resolve host: example.com` |
| `docker compose down -v` | 0 | no containers/volumes/networks after |

Verdict (offline): **PASS-refused** - egress refused at Compose-network
level (`internal: true`), DNS-class failure, identical in kind to the
PR #127 test 9 measurement. Combined Test 8 verdict per operator
decision (profile-scoped): **PASS-refused** on the offline profile,
generic-profile sub-verdict **FAIL-observed** stands. Host-firewall
denial beyond Compose `internal: true` was not tested.

## Test 6 live - importer guidance path (cheap rerun) + inherited evidence

The non-empty-target importer behaviour was already measured in PR #127
(`benchmarks/isolation-evidence.md`, test 6): `document_importer` into a
non-empty foreign deployment overwrote a DB row then crashed
`FileExistsError` - **FAIL-observed** for the native importer, inherited
here, not re-run (importer was not invoked in this run). What was
re-run cheaply is the documented fresh-target guidance path:
`stacks/paperless/restore_guard.py` pre-flight on a synthetic export dir
in a temp dir (no containers, no network):

| Command | Exit | Key output |
|---|---|---|
| `restore_guard.py stamp --export-dir <synthetic> --deployment-id deploy-a` | 0 | `STAMPED deployment_id=deploy-a sha256=49e700f4...` |
| `restore_guard.py check --target-deployment-id deploy-a --target-doc-count 2` | **4** | `REFUSE target_not_empty count=2` |
| `restore_guard.py check --target-deployment-id deploy-b --target-doc-count 0` | **3** | `REFUSE cross_deployment backup=deploy-a target=deploy-b` |
| `restore_guard.py check --target-deployment-id deploy-a --target-doc-count 0` | 0 | `ALLOW deployment_id=deploy-a target_doc_count=0` |
| `restore_guard.py check` on unstamped export | **2** | `REFUSE missing deployment identity (.deployment-id)` |
| `restore_guard.py check` without observed count | **2** | `REFUSE ambiguous target document count (must be observed, >= 0)` |

Verdict: **PASS-refused** on the documented guard path (measured this
run; refuses before the importer runs, fresh same-deployment target
allowed). Native importer direct path: **FAIL-observed (inherited,
PR #127)**. Combined Test 6 verdict per operator decision
(guard-as-control YES): **PASS-refused** as a documented-path control;
a shell operator can still bypass the guard and run the importer
directly - the guard is not claimed as a hard boundary.

## Static checker (rerunnable)

`python3 benchmarks/isolation_live_check.py` - exit 0, 0 mismatches
(see PR/#93 comment for the recorded run). It re-checks the
static/config parts: no embedder/pgvector/ollama service or provider/
embedding env in `stacks/paperless/compose*.yaml` / `.env.example`,
`internal: true` only in `compose.offline.yaml`, importer fresh-target
+ guard guidance in `stacks/paperless/README.md`, the guard exit-code
contract (stamp/check matrix in a temp dir), and that this evidence
file's verdicts still match those facts. It makes no network calls and
starts no containers; live behaviour above is not re-proven by it.

## Honest limits

- Test 5: curl probes to nonexistent service names failed as
  resolution timeout (exit 28, HTTP 000, `-m 5`) rather than
  connection-refused; the clean fail-closed signals are `getent` exit 2
  and socket `gaierror [Errno -2]`. The `llm_embedding_*` config
  columns exist in Paperless 3.5.1; their values were not read and no
  endpoint is configured in the stack env/compose (checker-enforced).
- Test 8: refusal is Compose-network level only (`internal: true`);
  no host firewall was exercised. Generic profile egress open is the
  observed result, not a defect fixed here.
- Test 6: the cheap rerun proves the guard, not the importer; the
  importer partial-overwrite result is inherited from PR #127.
- All-nine-refused is still **not** claimed; #93 stays open for the
  items the operator decisions scoped out (live embedder+pgvector).
