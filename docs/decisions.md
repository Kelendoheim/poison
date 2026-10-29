# Architecture decisions

Short records of choices that are expensive to reverse. Newest last.

## ADR-001: The event log is the ledger (SQLite)
Milestone 3 adds budgets, rate limits, and back-off, which all need durable
state. Instead of counters that must be incremented correctly, Poison records
what happened in an append-only `events` table and *derives* accounting from it:

- "pages today" is a count of `visit` events for the local civil date;
- "when did we last touch this domain" is a max over `ts_epoch`;
- "are we in challenge back-off" is the age of the last `challenge` event.

Counters drift after crashes, partial sessions, and concurrent writers; queries
over recorded facts cannot. The same table is what Milestone 5 (tracker ledger),
6 (dashboard), and 8 (eval harness) need to read, so there is one store rather
than four.

SQLite (stdlib, WAL, one file) over JSON Lines: transactional, queryable without
loading history into memory, and safe for the daemon plus CLI plus native
messaging host to open at once. Human readability is preserved by
`poison log --json`, which exports JSONL on demand.

Schema changes are versioned with `PRAGMA user_version`; migrations are explicit
and additive.

## ADR-002: One session at a time per install (run lock)
Budget checks are advisory reads followed by a write, so two concurrent sessions
could both pass a check. Rather than build reservation semantics into every
counter, Poison allows exactly one browsing session per install at a time,
enforced by a lock file holding pid and start time (stale locks are reclaimed).

This is also the right behavior for the product: a household where two
"housemates" browse in the same second from one machine is less plausible than
one where they take turns, and headed browser windows fighting for the screen is
a bad experience. Serialization removes a class of race conditions and improves
the disguise at the same time.

## ADR-003: Safety is one composable Guard, not scattered checks
Every check that can stop a navigation — pause switch, daily budget, quiet
hours, challenge back-off, per-domain rate limits, robots.txt, topic denylist —
lives behind a single `Guard` object with three questions: may this session
start, may I navigate to this URL, and was what I just loaded acceptable.

The driver no longer knows the rules, only the verdicts. Each verdict is a
`Decision(allowed, reason, fatal)`, where `fatal` ends the session and anything
else just skips a URL. Milestone 4's extension executor talks to the same Guard
over native messaging, so household mode and blend mode cannot drift apart in
their safety behavior, and new rules are added in one file with one test.

## ADR-004: The scheduler is a pure function; runners are thin
`due_sessions(household, settings, now, history) -> [ScheduledSession]` is pure
and deterministic from (persona.seed, date, index). It sleeps for nothing, opens
nothing, and is fully testable with a frozen clock. Execution is a thin loop
that the CLI drives now and the Milestone 6 daemon will drive later, with no
change to the scheduling logic.

Missed windows are **not** replayed. If the machine was asleep for six hours,
Poison does not fire six sessions to catch up: bursts are both the clearest
automation signal to a detector and the fastest way to earn the user's IP a
CAPTCHA. At most one catch-up session runs, and only if its window has not
closed.

## ADR-005: Pause and kill are files, not just commands
`poison pause` writes a `PAUSED` sentinel file in the data directory; the Guard
re-reads it before every navigation, so a pause takes effect mid-session within
one page. A file (not a database row or a signal) is deliberate: the user can
stop Poison with `touch`, inspect why it stopped with `cat`, and it keeps
working when the CLI, the daemon, or the database does not. `poison stop
--purge` additionally deletes persona browser profiles, so the panic button
leaves no residue.

## ADR-006: Approximate registrable domains, isolated in one module
Rate limits must group `www.example.co.uk` with `example.co.uk`, which needs the
public suffix list. Rather than take a dependency that fetches or vendors a
large list, `poison/urls.py` approximates eTLD+1 with a small multi-part suffix
table. The approximation is good enough for rate limiting and sameness checks,
and it is confined to one function with tests, so swapping in a real PSL later
touches nothing else.
