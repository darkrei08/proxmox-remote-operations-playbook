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

db, broker, webserver and consumer/OCR workers sit only on Docker
`internal: true` networks. The UI stays reachable via the published
loopback port (port publishing works on internal networks; egress
does not). No processing container gets a route to the internet or
to an upstream resolver, so DNS, IPv4, IPv6 and HTTP/HTTPS egress are
denied by construction rather than by host policy.

- Satisfies: processing-egress refusals by topology; local operator
  access via loopback publish unchanged; no host firewall change.
- Residuals to verify: any feature needing outbound calls (mail
  fetching, update checks, LLM endpoints in the APT pipeline) must
  live outside the internal network or be proxied explicitly; the
  APT-full stack's LLM path needs its own designed exception.
- Verification needed: disposable internal-network stack run through
  the full #205 probe matrix (incl. IPv6 rows still open in the
  baseline), plus an APT-pipeline variant check.

## Recommendation for the operator decision

B removes the host-firewall authorization blocker and matches the
already-measured internal-network refusal. A remains the fallback if
a future requirement allows in-container egress to specific hosts.
Either way #205 closes only after the chosen variant passes the full
matrix on a disposable stack and #206 reviews it independently.
