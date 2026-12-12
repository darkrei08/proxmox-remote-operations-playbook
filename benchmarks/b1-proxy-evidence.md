# STAB-05 B1 proxy topology - disposable prototype evidence (#205)

Date: 2026-12-12. Disposable project `b1proto` from
`origin/dev` 4d8cc34, synthetic fixtures only, no host firewall
change. Stack files: `compose.yaml` + `compose.b1-proxy.yaml` +
`compose.email.yaml` + `compose.apt-full.yaml` (Tika/Gotenberg).
Topology: webserver (incl. consumer/workers), db, broker, Tika,
Gotenberg ONLY on internal backend network; nginx ingress-proxy
(backend + frontend bridge, loopback publish 127.0.0.1:18098) with
fixed upstream `http://webserver:8000`. Startup `up -d` rc=0, 12.2 s.

## Measured capability finding (proxy hardening)

With `cap_drop: [ALL]` nginx failed twice, measured in logs:
entrypoint `chown("/var/cache/nginx/client_temp", 101)` emerg, then
worker `setgid(101)` emerg. Shipped candidate therefore re-adds only
`CHOWN, SETGID, SETUID` (documented in the compose file). Proxy idle
RAM 1.95 MiB / 128 MiB limit.

## Negative egress matrix (expected REFUSED for processing services)

Positive control first: probe container on the frontend bridge
fetched `https://example.com/` HTTP/2 200 - destinations reachable
in general. IPv6 positive control NOT RUN: the default bridge has
no IPv6 route either (`curl: (7) Failed to connect`), so IPv6
refusal below is observed as no-route on both sides.

| Probe (from container) | Expected | Observed |
|---|---|---|
| webserver DNS `example.com` | refused | `gaierror` name resolution failure |
| webserver direct DNS UDP 1.1.1.1:53 | refused | `OSError 101 Network is unreachable` |
| webserver TCP 1.1.1.1:80 | refused | `OSError 101` |
| webserver HTTPS example.com:443 | refused | `gaierror` |
| webserver TCP IPv6 2606:4700:4700::1111:443 | refused | `OSError 101` |
| webserver routes (`/proc/net/route`) | no default | only the backend subnet route, gateway none - no default route, hence no host/gateway path |
| db DNS / TCP 1.1.1.1:80 | refused | rc=2 / `Network unreachable` |
| broker TCP 1.1.1.1:80 + DNS (busybox) | refused | `REFUSED`, `DNS-FAIL` |
| proxy as forward proxy (`-x`) | no fetch | example content absent |
| proxy Host: example.com | no fetch | example content absent |
| proxy absolute-URI request | no fetch | example content absent |

The ingress-proxy itself sits on the frontend bridge and retains
direct egress capability by design (it is the governed exception
surface); tests above show it cannot be induced to fetch arbitrary
upstreams: fixed `proxy_pass`, no resolver directive, no variables.

## Functional (through published proxy port, loopback, host-side client)

- `GET /__b1_proxy_health` 200; login page 200 via proxy.
- Native `.txt` via consume dir, `.pdf`, `.eml`, `.docx`, `.xlsx`
  uploaded via API: all consumed, content markers found for every
  type (`B1NATIVE77`, `B1PDFMARKER88`, `B1EMLMARKER99`,
  `B1DOCXMARKER55` via Tika, `B1XLSXMARKER44` via Tika). Counts
  1->5 sequential.
- PATCH title 200; document download 20,218 bytes.
- Restart webserver+proxy: login 200 again, count persisted.
- BrowserOS visual login NOT RUN: this browser profile gets
  `ERR_CONNECTION_REFUSED` to the host loopback publish (both
  `127.0.0.1` and `localhost`); host loopback HTTP evidence above
  stands in. Interactive browser behavior still to re-verify from a
  same-host browser before any institutional claim.

## Resources (docker stats --no-stream, MiB)

Idle/final: webserver 549-640, db 39-67, broker 4-9, tika 204-205,
gotenberg 7.7 idle but 498.8/512 during conversions (near its
email-profile limit - residual to watch), proxy 1.95. Peak webserver
sampled during sequential ingestion: 695.3 MiB. Media volume 112K
for the 5 synthetic documents. No OOM/restarts observed. The B1
increment over the same stack is the proxy (~2 MiB idle); tika/
gotenberg belong to the apt-full layer, not B1. Total measured
stack idle ~1.3 GiB, within the APT Profile A 6 GiB envelope, but
no base-profile side-by-side rerun was done in this prototype.

## B2 (process separation) disposition

NOT NEEDED for this verdict: B1 passes the processing-egress matrix
with the upstream image intact. For the record, the pinned
Paperless 3.5.1 image s6 services include `svc-consumer`,
`svc-scheduler`, `svc-we*` (webserver), `init-migrations` etc.;
splitting them means maintaining a forked image - the cost B1
avoids. B2 remains fallback if #206 rejects the proxy exception
surface.

## NOT RUN / residuals

- Scanned-image PDF OCR ingestion, real LLM organizer path (dummy
  key only): NOT RUN in B1.
- Two-deployment B1 pair cross-access: NOT RUN (single deployment;
  consume-dir isolation covered by #233/#235, queue/db volumes are
  project-scoped by construction and rendered in static tests).
- IPv6 positive control, BrowserOS visual login: NOT RUN (above).
- Gotenberg 512 MiB limit near-saturation during conversions.
- Proxy container compromise/config drift remains the trust
  residual; `all_nine_refused` stays false pending #206/#93
  reconciliation - this prototype does not close #205 by itself.
- Independent review (reviewLoop run d7e626b3) verified the static
  topology sound, pass=false on the declared NOT RUN residuals
  above. Additional review note: the proxy's frontend-bridge IP
  is reachable from other host containers (host-routed), bypassing
  the loopback publish at network level; Django auth and
  ALLOWED_HOSTS still gate application access. Tracked for #206.
- The review iteration's host-firewall/systemd expansion was
  reverted before merge: outside this prototype's authorization
  (no host firewall changes). Host verified clean afterwards
  (no b1 files/unit/rules remain).
