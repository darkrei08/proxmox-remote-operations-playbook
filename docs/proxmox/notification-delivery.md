# Notification delivery verification and gated deploy pack

Status: `DESIGN / READ-ONLY VERIFIED CONFIG`. Notification *configuration*
was re-checked read-only on the PVE host and inside the PBS guest on
`2026-12-11` (host clock about `02:02+01:00` at observation). **No test
notification was sent, no mail command was invoked, and nothing was
changed on either system.** End-to-end delivery to an operator mailbox
remains `NOT VERIFIED` on every path below; what this document proves is
how far the configured path can be traced before that unverified hop.
Section D execution update (`2026-12-11`): the section D pack was
executed under its approval with the operator-approved local-mbox
remap recorded in section D steps 3 and 7; step 8 observation is
pending the next scheduled `06:17` run. Sections A-C remain the
pre-execution record.

Inputs read first: [disk-health-deployment-evidence.md](disk-health-deployment-evidence.md)
(Wave B inventory, the N1 gated steps, and the N2/N3 appends),
[thin-pool-reconciliation.md](thin-pool-reconciliation.md) (N4 offline
note), the notification-relevant lines of
[ssh-network-assessment.md](ssh-network-assessment.md) (none found: that
document has no notification section), and sections 6/8 plus the
Notifications subsection of [pbs-restore-drill.md](pbs-restore-drill.md)
(PBS job-notification context, issues #31/#26).

Privacy rule for this document, as in the rest of the directory: types,
counts, and classes only. No address, e-mail, guest ID or name, storage
name, serial, job-internal identifier, or target-internal config value
was recorded, even where a read returned one.

## A. Delivery map today

Hop verdicts: `PROVEN-CONFIG` means the running configuration and the
local binaries/services on that hop were observed; it never means a
message arrived anywhere.

### PVE path: jobs -> sends to local postfix

| Hop | Observed (2026-12-11, read-only) | Verdict |
|---|---|---|
| Backup jobs that can emit | 2 job sections in the cluster job config; 0 sections carry an explicit notification-mode key, so the code default (`auto` in the vzdump job code) applies | `PROVEN-CONFIG` (absence of override observed) |
| Matcher scope | 1 matcher, origin `builtin`, mode `all`: every notification event type PVE emits is in scope. The matcher-field vocabulary for the `type` field includes a `vzdump` event class; the other matchable fields are hostname and job-id classes (values not recorded) | `PROVEN-CONFIG` for scope |
| Matcher -> target | The matcher's single target reference resolves (by internal name mapping, never recorded) to the one sendmail target below | `PROVEN-CONFIG` |
| Target existence | 1 target, type `sendmail`, origin `builtin`. No target-internal value (including which user address it resolves to) was read into this document | `PROVEN-CONFIG` (type/origin/count only) |
| sendmail shim | `/usr/sbin/sendmail` present and executable | `PROVEN-CONFIG` |
| Local relay | `postfix` service `active` and `enabled`; mail queue empty at observation (0 queued IDs) | `PROVEN-CONFIG` |
| Operator mailbox | Whether the pam root user has an address on file, and whether any message reached it, were not established in this pass and no test was sent | `NOT VERIFIED` |

Reading: backup-job-failure events are covered by matcher *scope*
(mode `all` plus the `vzdump` type class in the field vocabulary), and
the configured route continues without a gap to the local postfix
submission shim. The first hop that cannot be proven from config alone
is the last one: resolution of the builtin sendmail target to a real
mailbox, and arrival there. Verify/GC/prune events on the PVE side are
not PVE job classes at all (they are PBS job classes, next section);
the PVE-side backup tasks that feed PBS are covered as `vzdump` above.
Delivery overall: `NOT VERIFIED`.

### PBS path (inside the backup guest, a separate mail stack)

The PBS guest was resolved at runtime over `pct exec` and is not named
here. Its local mail stack is its own postfix instance, independent of
the host's.

| Hop | Observed (2026-12-11, read-only) | Verdict |
|---|---|---|
| Per-job notification fields | 1 verify job, 1 prune job, and the GC job record carry **no** notification/matcher/target key; the verify-job create/update help (rechecked) exposes no notification option | `PROVEN-CONFIG` (routing is matcher-only) |
| Matcher scope | 1 matcher, origin `builtin`, mode `all`, with an inverted exact filter: type class `prune` at info severity. Inverted, that routes **everything except successful (info) prune notifications** to its target: failed/warning verify, prune, and garbage-collection results are in scope; a successful prune is deliberately silent | `PROVEN-CONFIG` for scope |
| Matcher -> target | The matcher's single target reference resolves to the one sendmail target below | `PROVEN-CONFIG` |
| Target existence | 1 target, type `sendmail`, origin `builtin` (value-level detail of the target was not recorded) | `PROVEN-CONFIG` (type/origin/count only) |
| Guest sendmail shim + relay | `/usr/sbin/sendmail` executable in the guest; guest `postfix` and `proxmox-backup` services both `active`; guest mail queue empty (0 queued IDs) | `PROVEN-CONFIG` |
| Guest delivery evidence | Guest postfix journal over the retained window queried (30 days): 87 lines, 0 `status=` classes of any kind | No delivery shown; `NOT VERIFIED` |
| Operator mailbox | As on PVE: address resolution and arrival not established, no test sent | `NOT VERIFIED` |

Reading for the weekly verify job specifically: there is no per-job
notification setting to enable, and none is needed for failure classes -
the builtin inverted matcher already covers a non-info verify result.
A *successful* weekly verify is an info-severity event with type class
`verify`, so it also routes (only info prune is excluded). Backup
client failures surface on the PVE side as `vzdump` results (previous
section); PBS-side task results for prune/GC/verify are covered by the
scope rules above. Delivery overall: `NOT VERIFIED`.

### Collector path: local-only today

| Hop | Observed (2026-12-11, read-only) | Verdict |
|---|---|---|
| Installed collector | Gate A copy still installed (SHA-256 prefix `f4b34983bd07`, mode `0755`); the N1-N4 repo script is **not** installed | `PROVEN-CONFIG` |
| Cron wiring | Exactly 1 schedule entry (daily `06:17` class); 0 `DISK_HEALTH_NOTIFY_CMD` lines, 0 `DISK_HEALTH_METRICS_FILE` lines, 0 `MAILTO` lines in the collector cron file | Local-only by config |
| Alert hand-off | `logger` to the local journal only (Gate A evidence); no send path exists in the installed copy | Local-only `PROVEN-CONFIG` |

### Existing delivery evidence (counts only, unattributed)

Host postfix journal, retained window queried as `--since "30 days ago"`
(short-iso format; sender and recipient deliberately not recorded, so
nothing here is attributed to PVE, PBS, smartd, or cron):

| Class | Count |
|---|---:|
| `status=sent` lines, all via the local delivery service class | 25 |
| `status=bounced` lines, all via the SMTP relay class (non-local relay) | 50 |
| `status=deferred` lines | 0 |
| `status=expired` lines | 0 |
| qmgr-class lines / pickup-class / cleanup-class lines | 150 / 50 / 125 |

Local mail spool file count at observation: 0 entries. This proves the
host postfix processed local submissions in the retained window with
some local successes and some non-local bounces. It does **not** prove
that any PVE/PBS/smartd notification reached an operator mailbox.

### smartd state (feeds section C)

`smartmontools` is `active` and `enabled`, with exactly 1 active
`DEVICESCAN` line. Correction to the Wave B inventory: that inventory
counted active lines *mentioning the word mail* (0) and concluded
smartd does not mail. The directive in fact carries the `-m` and `-M`
flags (presence classes only are recorded here; token count 10), the
`-M exec` argument points at the stock warning script, that script is
present and executable, and both a `mail`-family command and the
sendmail shim are present on the host. smartd is therefore wired to
hand mail to the local stack today; whether that mail reaches an
operator mailbox is `NOT VERIFIED` (no test sent; the unattributed
journal counts above cannot be assigned to smartd).

## B. Gated test procedures (text only, NOT RUN)

Approval grouping. One operator approval can cover this whole section
plus the deploy pack in section D, as a single gated unit: the three
real test sends below (one per path), the synthetic sink checks, and
the pack install. It covers exactly one send per path, to the
already-configured destinations, for the sole purpose of observing the
evidence classes listed. It does not cover running a verify job, a
backup job, or a SMART self-test to manufacture a failure, any config
edit beyond the pack, or any second send. Anything beyond that needs
its own approval. Exact commands are written with placeholders; target
names and recipients are resolved live at execution time and recorded
nowhere.

### B1. PVE notification target test (one send)

```bash
postqueue -p | <count-queued-ids>                 # pre-check: expect class 0
pvesh create /cluster/notifications/targets/<target-resolved-live>/test
postqueue -p | <count-queued-ids>                 # post-check: back to class 0
journalctl -u postfix --since "-5 minutes" -o short-iso --no-hostname \
  | <count-status-classes-only>                   # expect exactly +1 sent-class
```

Expected observable evidence: command exit 0; queue returns to empty;
journal status-class delta is one `sent` (local relay class) and zero
new `deferred`/`bounced`; operator confirms one test message in the
mailbox. Abort conditions: pre-check queue non-empty (stop, inspect
class counts only, do not flush); command error; queue not empty after
a short observation window; any `bounced`/`deferred` increase. On abort,
send nothing further and report the class counts.

### B2. PBS path test (one send, no verify run)

There is no per-job switch to flip (section A), and running the weekly
verify job solely as a notification test is **not** part of this
procedure: on the installed version a verify run cannot be scoped to
one snapshot, so it would become a full-datastore scan (see
[pbs-restore-drill.md](pbs-restore-drill.md) section 6). The gated
test is, in order:

1. Read the installed `notification target` help at gate time. If a
   target-test subcommand exists, run exactly that, once, inside the
   guest (`pct exec <pbs-resolved-live> -- proxmox-backup-manager
   notification target <...test-form>`), with the same pre/post queue
   and journal status-class counts taken **inside the guest**.
2. If no target-test form exists, do not improvise a failure: record
   `NOT VERIFIED` for the PBS send hop and treat the next scheduled
   weekly verify result (success or failure, read from the PBS task
   log at that time) as the first observable, with guest queue/journal
   class counts taken around it under a separate observation approval.

Expected evidence (form 1): exit 0, guest queue back to class 0,
exactly +1 `sent` class in the guest journal, operator mailbox
confirmation. Abort conditions: any sign the only available test form
would start a verify/backup/prune/GC execution (stop; use form 2);
guest queue non-empty before the test; any `deferred`/`bounced`
increase after it. The existing job schedules are not modified.

### B3. smartd test mail (one send)

```bash
postqueue -p | <count-queued-ids>                 # pre-check: expect class 0
<stock-warning-script-or wrapper from section C> <synthetic-args-as-smartd-would-pass>
postqueue -p | <count-queued-ids>                 # post-check: back to class 0
journalctl -u postfix --since "-5 minutes" -o short-iso --no-hostname \
  | <count-status-classes-only>
```

The exact synthetic argument shape is taken from the installed script's
own documented interface at gate time (read-only), never invented. No
`smartctl -t` self-test is run to provoke a real warning. Expected
evidence and abort conditions are the same classes as B1: +1 `sent`,
queue empty afterwards, operator confirmation; abort on pre-existing
queue backlog or any `deferred`/`bounced` increase.

## C. smartd MAIL wiring proposal

Current shape (already installed, section A): one `DEVICESCAN` line
whose flag classes include `-m` (address argument class: the local
root user) and `-M exec` (stock warning script), alongside the
standby/monitor flags. Two gated options, smallest first:

**Option 1 (recommended): keep the installed shape, prove it.**
Add nothing. The `-m root -M exec <stock warning script>` wiring
already hands smartd warnings to the local mail stack via the `mail`
command. The only gated action is the B3 test send, plus reading the
host alias/mailbox chain for the local root user at gate time
(class-level only) so the last hop is understood before it is relied
on. If B3 shows arrival, smartd alerting is done with zero config
change.

**Option 2 (only if a fixed external recipient is wanted):**
replace the `-M exec` argument with a root-only wrapper (mode `0700`,
owned by root, on the host only; its recipient literal exists only in
that host file, never in this repo):

```text
DEVICESCAN -d -n standby,10,Q -m <root-only-recipient-class> -M exec /usr/local/bin/smartd-notify-rootonly
```

i.e. the same directive shape with the exec target swapped; the
wrapper receives smartd's warning on stdin/argv exactly like the stock
script and forwards it to the fixed recipient via `/usr/sbin/sendmail`.
Everything after the exec hop is then identical to the collector
wrapper in section D, so both paths share one tested mail shape.
Remap note (`2026-12-11`): if this wrapper is installed, it must use
the same local mbox-append shape as the remapped collector wrapper in
section D step 3; the sendmail-to-root shape must not be used, because
that forward bounces identically (section D step 7 evidence).

Interaction with the collector (no double-alert policy): smartd owns
device-fault *events* (SMART health/predictive-failure classes emitted
by the drive firmware); the collector owns *trend* classes it computes
itself (CRC delta against baseline, reallocated/pending counters,
per-class temperature thresholds, thin-pool/VG capacity). The
collector does not parse smartd output today, and neither path
suppresses the other: if a drive both fails a SMART health check and
crosses a collector threshold on the same morning, two messages are
corroboration, not duplication, and no code change is proposed to
dedupe them. Temp-critical and failing-health overlap is accepted
under this policy and stated here so it is a decision, not an accident.

Rollback (gated, text only): back up `/etc/smartd.conf` to a dated
directory under `/root` (mode `700`, Gate A pattern); restore that
copy (removes the Option 2 directive and wrapper reference); restart
`smartmontools` under the same approval; re-check service `active`,
exactly 1 `DEVICESCAN` line, queue class 0. Queued test mail, if any,
is inspected by class counts first and left for an explicit operator
decision; nothing is flushed silently.

## D. Consolidated collector deploy pack (ONE gated unit)

This is the single approval-gated install unit for N1-N4. It was
executed `2026-12-11` under this approval, with the operator-approved
remap recorded in steps 3 and 7 below; step 8 is pending by calendar.
As-deployed record (`2026-12-11`): the installed collector SHA-256
equals the pinned table value below; cron env
`DISK_HEALTH_NOTIFY_CMD` and
`DISK_HEALTH_METRICS_FILE=/var/log/disk-health.prom` are in place and
the schedule line is untouched; a backup of the previous script, cron
file, and old wrapper is kept on the host under `/root` in a dated
`2026-12-11` directory, mode `700`. The artifact is the current repo
script, which already contains all four changes offline: N1 stdin
notify hook (`DISK_HEALTH_NOTIFY_CMD`), N2 per-class temperature
thresholds, N3 optional metrics textfile (`DISK_HEALTH_METRICS_FILE`),
N4 capacity alerts.

| Item | Value |
|---|---|
| Artifact | `scripts/proxmox/disk-health.sh` |
| SHA-256 (full) | `2b0e4e0ffbd64a5d06e9f57357a0fc7dd9a6fb5bc844ef2156954b3156a7b58d` |
| Size / repo mode | 25121 bytes / `0755` |
| Offline gate (rerun in this ticket) | `bash tests/disk-health/run.sh`: 56 passed, 0 failed; `shellcheck -S warning`: clean |

Pin refreshed 2026-12-11 after the B11 cron-PATH fix (case 55) and the
wrapper-mode guard (case 56); the previous pin is superseded.

Pre-checks (read-only, before touching anything): offline gate above
green in the execution worktree; host installed-script SHA-256 and
mode recorded; exactly 1 cron entry for the collector; state directory
file count recorded; log line count recorded; mail queue class 0;
postfix `active`. Abort if any pre-check differs from these recorded
values without an explanation.

Install steps (each under the one approval below):

1. Back up the installed script and `/etc/cron.d/disk-health` to a
   dated directory under `/root` on the host, mode `700` (Gate A
   pattern); verify the backup copy's checksum matches the pre-install
   host copy.
2. Install the repo script to `/usr/local/bin/disk-health.sh`, mode
   `0755`, via a temporary file moved into place; host `sha256sum`
   must equal the full digest in the table.
3. Install the root-only notify wrapper at
   `/usr/local/bin/disk-health-notify`, owner root, mode `0700`. The
   owner-execute bit is required because the collector (and smartd, for
   its wrapper) execs this path directly, so a non-executable mode
   would fail permission-denied at first delivery, while `0700` stays
   root-only because cron and smartd run as root. As deployed
   `2026-12-11` (operator-approved remap), the installed shape is a
   local mbox append, not a sendmail submission (text only; no
   recipient address exists on this path):

   ```sh
   #!/bin/sh
   exec 9>>/var/mail/diskhealth-alerts
   flock 9
   { printf 'From_ disk-health-notify\n';
     printf 'Subject: disk-health alert\n\n'; cat; } >&9
   ```

   The mbox at `/var/mail/diskhealth-alerts` is root-owned and
   owner-only. The wrapper reads the alert line the collector pipes
   to its stdin (the N1 contract: one executable path, no arguments),
   appends the `From_` separator, the `Subject:` line, then the alert
   stdin verbatim to that mbox under `flock`. No postfix hop, no
   forward. Why remapped: the original sendmail-to-root path failed
   arrival - the local hop showed `status=sent` via the
   `proxmox-mail-forward` class, then the forwarded copy bounced at
   the external mailbox (`dsn 5.7.1`) minutes later, same message-id
   on both hops (step 7 evidence).
4. Add the cron environment to `/etc/cron.d/disk-health`, keeping the
   existing schedule line byte-identical:

   ```cron
   DISK_HEALTH_NOTIFY_CMD=/usr/local/bin/disk-health-notify
   DISK_HEALTH_METRICS_FILE=/var/log/disk-health.prom
   ```

   The metrics line is the N3 path; it may be omitted, in which case
   behaviour is exactly as before N3. No `MAILTO` is added.
5. Synthetic run (no real devices, no real state, no real mail): temp
   state/log/metrics paths, a sink file as `DISK_HEALTH_NOTIFY_CMD`,
   fake `smartctl` first on `PATH`; assert exit-code contract, sink
   receives at most the genuine alert class(es), and the real state
   baselines, real log, and real queue are untouched (counts and
   checksums before/after).
6. One manual run of the installed collector with the **sink** still
   wired (env override on the command line only, real state paths
   excluded by the temp-path overrides): verify log append class,
   metrics file written to the temp path, and real CRC baselines
   unchanged. A quiet run (sink empty, exit 0) is a pass, not a gap.
7. One approved real delivery: invoke the installed wrapper once with
   a synthetic test line (not a collector run, so baselines cannot be
   disturbed). Remapped-path evidence (`2026-12-11`, proven): the mbox
   contained the synthetic test line; then a collector run with temp
   state/log paths emitted the genuine capacity `CRITICAL` alert
   (vg-free below threshold) through the installed wrapper into the
   mbox; mail queue class 0 throughout; real collector state
   checksums unchanged by the temp-path runs; no bounce generated on
   this path. Pre-remap attempt (failed arrival): the original
   postfix-class evidence (local hop `status=sent` via the
   `proxmox-mail-forward` class, then the forwarded copy bounced at
   the external mailbox, `dsn 5.7.1`, minutes later, same message-id
   on both hops) describes that attempt only; per the abort criteria
   below, the arrival requirement was not met by that path. The
   B2/B3 sends may be bundled under the same approval.
8. Observe the next scheduled `06:17` run: exit contract unchanged,
   alert (if any) in the local mbox, metrics timestamp fresh if
   enabled, queue empty. Status as of `2026-12-11`: **PENDING - not
   yet observed, due next morning at the next scheduled `06:17`
   run; not claimed as done.**

Abort conditions (stop at any step, leave the backup in place, report
class counts): artifact checksum mismatch at any point; offline gate
red; pre-check queue non-empty or postfix inactive; wrapper mode not exactly
`0700`; synthetic run touches real state/log/queue (any count or
checksum change); exit-code contract differs from the offline cases;
real-delivery evidence shows `deferred`/`bounced` increase or mailbox
non-arrival after the queue drains.

Rollback (exact, text only): restore script and cron file from the
step-1 backup (`cp -a` of both files back to `/usr/local/bin/` and
`/etc/cron.d/`), remove `/usr/local/bin/disk-health-notify`, verify
restored script `sha256sum` against the backup checksum, confirm
exactly 1 cron entry and no `DISK_HEALTH_*` env lines remain. On
the remapped path the rollback is unchanged in effect: restore the
backup script and cron file and remove the wrapper; the
`/var/mail/diskhealth-alerts` mbox file may remain or be removed,
by operator choice. CRC
baseline files are **retained untouched** throughout (same
one-number-per-disk format in both versions; no baseline reset), and
the metrics file, if created, is left in place or removed by explicit
operator choice. Queued mail, if any, is inspected by class counts
first; nothing is flushed silently.

Approval sentence template (the one gated unit; fill the date only):

> Approve the N5 consolidated pack as written on <date>: install
> `disk-health.sh` SHA-256 `2b0e4e0ffbd6...` (prefix) with the
> root-only notify wrapper (mode `0700`, local mbox delivery to a root-owned owner-only mbox),
> cron env `DISK_HEALTH_NOTIFY_CMD` (and optional
> `DISK_HEALTH_METRICS_FILE`), the synthetic sink checks, one real
> test send per path (PVE target, PBS target-or-observation, smartd),
> and the documented rollback; no other config change, no verify/
> backup/SMART self-test run, no schedule change.

## E. B11 status line

Observation time: host clock `2026-12-11T02:02+01:00` (checked at the
start of this pass, about `02:00+01:00`). The first scheduled run of
the Gate A artifact is due `2026-12-11 06:17`, which is **after** the
observation time.

- Collector log lines dated `2026-12-11`: **0** (the log holds only
  `2026-12-08` and `2026-12-10` blocks; 22 lines total, 0 `UNKNOWN`).
- Cron journal mentions of the collector today: 0.
- Verdict: **B11 NOT YET DUE** at observation time. Next expected run:
  `2026-12-11 06:17` host time. Expected block classes when it fires
  (from the Gate A manual runs): one hwmon group plus one line per ATA
  disk (4), CRC deltas against the current baselines, no `UNKNOWN`
  unless a device read fails.
- B11 evidence therefore stays open by the calendar only; closing it
  needs one read-only recheck after `06:17` today, which this ticket
  (observed about 02:00) cannot perform. Recorded here as the precise
  pending item rather than assumed.

## Verification for this document

| Command | Result |
|---|---|
| `bash tests/disk-health/run.sh` (repo script at the pack pin) | `PASS` (56 passed, 0 failed) |
| `shellcheck -S warning scripts/proxmox/disk-health.sh` | `PASS` |
| `sha256sum scripts/proxmox/disk-health.sh` | `2b0e4e0ffbd64a5d06e9f57357a0fc7dd9a6fb5bc844ef2156954b3156a7b58d` |
| Markdown relative-link check from [CONTRIBUTING.md](../../CONTRIBUTING.md) | `PASS` (see ticket report) |
| `git diff --check` | `PASS` (see ticket report) |
| `bash scripts/checks/privacy-scan.sh docs/proxmox/notification-delivery.md docs/proxmox/README.md` | `PASS` (see ticket report) |
| Host/PBS read-only config reads (pvesh notification classes, guest manager list/show classes, service/queue states, journal status-class counts, smartd flag-presence classes, collector log date classes) | Collected as aggregates above; no host or guest write, no notification invoked |

NOT RUN: no test notification sent on any path (PVE target test, PBS
target test, smartd test mail all remain gated procedure text);
no `sendmail`/`mail` invocation; no verify, backup, prune, or GC run;
no SMART self-test or write-mode SMART command; no config edit, install,
cron change, or service restart on host or guest; no `git push`, merge,
or tag. The branch stays in `DEVELOPMENT` pending explicit merge
authorization.
