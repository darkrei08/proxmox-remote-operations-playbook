# #89 ingestion-path verification evidence (disposable stack)

Date: 2026-12-10. Runs: implementation `ff3e0b53`, independent review
`969f7dd0` (read-only; stack already destroyed at review time).
Environment: disposable Compose stack from `stacks/paperless/` (base +
profile-a, digest-pinned images cached on this Docker host), loopback
port 18081, synthetic fixtures only, project `paperless-smoke`.
Cleanup verified by both runs: containers, volumes, network, temp dir,
and the disposable GreenMail instance all removed; ports free; worktree
clean.

Follow-up: PR #163 later verified the remaining IMAP mail-rule retention
criterion; see [mail-rule-imap-evidence.md](mail-rule-imap-evidence.md).
The NOT VERIFIED statements below remain the accurate boundary of this
2026-12-10 run, not the current status of #89.

## Verified

| Path | Result |
|---|---|
| Boot + healthchecks | All healthy; login page HTTP 200 via `localhost` (127.0.0.1 returns 400 DisallowedHost because `PAPERLESS_URL` restricts Host - security settings were not weakened) |
| Consume directory | `smoke-born_digital-it-1.txt` consumed; host SHA-256 == API checksum == in-container `sha256sum` of the stored original (byte-identical) |
| API upload (txt) | `smoke-born_digital-en-1.txt` via `POST /api/documents/post_document/` HTTP 200; original byte-identical by the same triple hash agreement; extracted content non-empty (463 chars) |
| API upload (image) | Scanned PNG (it, clean variant) HTTP 200; original byte-identical; OCR text layer present at stack level (content length reported 337 chars - see open detail below) |
| Email rule (attachment) | Disposable GreenMail on the private Compose network (loopback-only mapped ports). Mail account + rule created via API (201s), attachments-only scope. EML with a txt attachment delivered via SMTP; processing via the worker path (`.delay()`) consumed the attachment as a document (+1), original byte-identical |

## Documented failure mode (not hidden)

Triggering mail processing synchronously with `.apply()` inside
`manage.py shell` fails: the mail consumer downloads attachments to a
temp directory and consumes them via a Celery chord; in synchronous
mode the temp directory is cleaned before the async consumer runs
(`ConsumerError: ... File not found`, ChordError). The production path
(scheduled beat + worker via `.delay()`) succeeded on retry with a
fresh EML. This is an invocation-mode artifact, not a stack defect;
no security setting was loosened to make it pass.

## NOT VERIFIED / open details

- **Email retention semantics**: the rule's post-processing action
  (mark-read/move/delete) and the message's permanence in the mailbox
  after processing were not checked. Issue #89's "email originals
  retained per WF-08 native behaviour" criterion is therefore **not
  proven** and remains open.
- **content_len 337 vs expected 333**: the scanned PNG's expected text
  is 333 characters; the API content length reported during the run was
  337. The +4 delta is consistent with OCR whitespace/newline
  differences, but the raw OCR output was not retained, so the delta is
  recorded as reported, not explained.
- EML body consumption, `.eml`-as-document consumption, nested MIME,
  and PEC/`daticert.xml` semantics: out of scope for native V0-2
  (WF-08/P1 downstream), not tested here.
- Boot/login and runtime hash agreement are historical run records;
  the independent review confirmed fixture hashes, cleanup state, and
  architectural plausibility, and could not re-execute the destroyed
  stack (by design).

## Conclusion

Directory, API-upload, and email-attachment ingestion paths are
verified end-to-end on the pinned stack with byte-identical original
preservation. Issue #89 stays open for the email-retention criterion
only.
