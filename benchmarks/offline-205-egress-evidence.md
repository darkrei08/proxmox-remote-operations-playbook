# STAB-05 #205 residual egress evidence (disposable, 2026-12-12)

Disposable project `paperless-205` (loopback 18005) with
`compose.yaml` + `compose.offline-usable.yaml`. Login page from host:
HTTP 200 (authorized local browser path works).

Measured probes (docker exec per service):

| Service | DNS example.com | HTTPS hostname | HTTPS IPv4 1.1.1.1 | HTTPS IPv6 |
|---|---|---|---|---|
| webserver | resolves (A+AAAA) | 200 | 200 | refused (curl 7, connect fail) |
| db | DNS_FAIL | n/a (no curl in image) | n/a | n/a |
| broker | DNS_FAIL | n/a (no curl in image) | n/a | n/a |

Verdict, honest split:
- db/broker: internal backend only — no DNS resolution. PASS for the
  data path. TCP probes inside those minimal images were NOT RUN
  (no curl/nc); DNS failure is the observed signal.
- webserver: dual-homed on the bridge frontend, so it keeps NAT
  egress (HTTPS 200 by IP and hostname). IPv6 egress refused on this
  host (no route/NAT66), recorded as observed, not designed.
- `/dev/tcp` probes are invalid in these `sh` images (no such device);
  curl probes replaced them.

Therefore the #205 acceptance "egress attempts refused" is **not**
met by Compose alone for the webserver process, which also hosts the
consumer/OCR worker in this scaffold. Closing it needs one of:
(a) host firewall egress policy for the webserver container/bridge
(operator-authorized, never applied by this run), or
(b) splitting consumer/OCR into a backend-only service so only a
thin frontend holds the publish — a scaffold change, not done here.

Generic-profile verdict stays separate; `all_nine_refused` is not
claimed from this evidence. #205 stays OPEN with this residual.

Teardown: compose down + own `paperless-205_*` volumes removed;
pre-existing `paperless_*` volumes untouched.

## Recheck 2026-12-12 (operator-authorized, disposable)

Project `paperless-eg205` (loopback 18095) on origin/dev `8a3866e`,
`compose.yaml` + `compose.offline-usable.yaml` only. No host firewall
change was made or authorized. Login page from host: HTTP 200 after
50s (authorized local path works).

Probes (`docker exec`, 5s timeouts; webserver via python3
socket/urllib, db/broker via nslookup/nc):

| Service | DNS example.com | HTTPS hostname | HTTPS/TCP IPv4 1.1.1.1:443 | IPv6 [2606:4700:4700::1111]:443 |
|---|---|---|---|---|
| webserver | resolves (A+AAAA) | HTTP 200 | reached (HTTP 403 from peer) | unreachable (errno 101) |
| db | SERVFAIL | TCP FAIL | TCP FAIL | TCP FAIL |
| broker | SERVFAIL | TCP FAIL | TCP FAIL | TCP FAIL |

Verdict unchanged, now with TCP evidence for db/broker:
- db/broker on internal backend: PASS (no DNS, no TCP egress v4/v6).
- webserver dual-homed: IPv4/hostname egress OPEN (403 proves
  reachability; status differs from the earlier 200 run, reachability
  is the signal). IPv6 refused is host routing, not a designed control.
- #205 acceptance still not met by Compose alone for the webserver
  process; closing needs host firewall policy (operator-authorized,
  not applied here) or splitting consumer/OCR backend-only. #205
  stays OPEN.

Teardown: compose down -v (own `paperless-eg205_*` volumes/networks
removed), worktree/branch removed after merge.
