# #205 closure options - egress denial designs (decision pending)

Status: comparison only. No host firewall rule was changed and no
option is implemented by this comparison. `all_nine_refused` remains
false; #205, #206 and #93 stay OPEN until their acceptance criteria
and the independent security review are satisfied. Measured baseline:
`benchmarks/offline-205-egress-evidence.md` (direct stack webserver
egress allowed; internal-network stack refused; see that file for the
per-probe DNS / IPv4 / IPv6 / HTTP(S) matrix and its residuals).

## Option A - scoped host-level egress denial

Host firewall (nftables) rules deny egress from the Paperless stack
containers except authorized local paths: DNS (53), IPv4, IPv6 and
HTTP/HTTPS (80/443) refused for container source addresses, while
loopback-published UI access from the operator host keeps working.

- Satisfies: full matrix if rules cover every container network
  namespace (both stacks) and both address families.
- Cost/risk: needs explicit operator authorization for a persistent
  host change (not granted in this cycle); rules must survive reboot
  and must not break unrelated stacks sharing the host NAT.
- Verification needed: repeat the #205 disposable probe matrix
  against a stack on the default network with rules installed.

## Option B - architecture: processing on internal-only networks

db, broker and consumer/OCR workers sit only on Docker
`internal: true` networks: no route to the internet or to an
upstream resolver, so their DNS, IPv4, IPv6 and HTTP/HTTPS egress
are denied by construction rather than by host policy. Measured
constraint: on this Compose version an `internal: true` network
plus a published port never binds (host curl 000 vs container 200;
see `compose.offline.yaml` header), so the UI cannot be served by
publishing the webserver port directly. The shipped
`compose.offline-usable.yaml` topology therefore dual-homes the
webserver (frontend bridge + internal backend), which reopens
webserver egress on the bridge - exactly the #205 residual. A
closed variant needs a separate frontend container on the bridge
that only reverse-proxies to the webserver, keeping every worker
internal-only; the frontend's own egress then remains the surface
to govern (proxy rules or Option A rules scoped to it).

- Satisfies: worker/db/broker egress refusals by topology; no host
  firewall change. Does NOT by itself close webserver/frontend
  egress - that remainder is Option A's job on one container.
- Residuals to verify: any feature needing outbound calls (mail
  fetching, update checks, LLM endpoints in the APT pipeline) must
  live outside the internal network or be proxied explicitly; the
  APT-full stack's LLM path needs its own designed exception.
- Verification needed: disposable internal-network stack run through
  the full #205 probe matrix (incl. IPv6 rows still open in the
  baseline), plus an APT-pipeline variant check.

## Recommendation for the operator decision

B (corrected) closes worker egress without a host change but leaves
the webserver/frontend bridge as the designed exception; A alone
covers every container at once. The realistic closure is B for
workers plus A scoped to the frontend container, or A alone. Either
way #205 closes only after the chosen variant passes the full
matrix on a disposable stack and #206 reviews it independently.
