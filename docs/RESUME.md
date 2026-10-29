# Poison checkpoint — 2026-10-29

## Start here
Paused at Dane's request to conserve LLM quota/context. No further feature work
is authorized by this checkpoint itself. No feature edits are in flight.

- Server checkout: `/root/projects/poison`; branch `main`.
- Private remote: `git@github.com:helpful-HAL/Poison.git`.
- Latest implementation commit: `7bab7606cc0400cc6fa8e322e6a7d6b0fc281d95`.
  A later documentation-only checkpoint commit is expected; inspect Git, do not
  assume this implementation SHA must equal HEAD.
- Milestones 1–3 and 4a complete. 4b is next; full blend mode remains unfinished.

Read-only preflight, from the checkout:

    git status -sb
    git log -3 --oneline

Do not reset/stash/discard unexpected changes. No pending subagents or build
jobs were intentionally left running. Recheck live state if that matters.

## What exists
Household persona engine + visible Chrome sessions; shared SQLite event ledger,
Guard, daily budgets, cooldowns, pause, kernel-backed session lock; deterministic
scheduler with at-most-once claims and no backlog replay. `run --watch` is
foreground only, not a service.

4a adds `poison-native`: bounded native-endian JSON frames (64 KiB), exact
Firefox caller ID, safe errors, read-only `hello/status/next`. The manifest
command only prints JSON. No registration, add-on or browser executor exists.
Read-only DB snapshots do not migrate or append events; SQLite WAL/SHM
coordination files may still change. Preview is never navigation permission.

## Verified evidence at implementation commit
- Independent review approved; final suite: 266 passed, no skips on Linux
  CPython 3.11.16, 3.12.14, 3.13.15, 3.14.7, and available 3.15.0rc2.
  This is NOT verification of Dane's exact macOS/Python 3.15.2 environment.
- Ruff check/format and sdist/wheel build passed.
- Installed-wheel real subprocess round-tripped native requests, rejected
  mutation, preserved household bytes, created no DB or host registration.
- Actual Firefox integration and measured profile-poisoning efficacy unverified.
- Remote Actions unobserved; last checked gh was unauthenticated. SSH push does
  not imply API access. Never request tokens in chat.

## Mac testing checkpoint (user-reported, not live system state)
Checkout `~/Projects/Poison`; uv 0.13.6, Python 3.15.2, installed Chrome.
Existing household uses America/New_York. Manual Morgan session logged three
pages and normal completion. Watch correctly said nothing due and was stopped
with Ctrl-C. A due slot automatically launching on the Mac remains unverified;
no background watcher was left enabled in the reported test.

Do not rerun init or overwrite data. Commands use `uv run poison ...`, not bare
`poison`. Morgan's future slot displayed ran because the manual test consumed
that same plan ID; it did not execute a future scheduled session early.
Fish-medication product pages are a navigation-policy boundary case, not proof
of human-health targeting or purchase; review before unattended real-profile use.

## Next bounded work, only on resumption approval
4b: design the opt-in Firefox authorization/receipt lifecycle, sharing Guard,
budgets and lock. Address owned-tab cleanup, redirects/action blocking, challenge
stop and disconnect behavior before browsing. No automatic real-profile access.
Keep cookie partitioning/tracking protection on; background dwell is not proof
of ad exposure. Build/test in isolated profiles, then guide a supervised Mac test.

## Minimal lookup / verification
- Scope: `docs/design.md` milestones; architecture: `docs/decisions.md`.
- Firefox/native contract and sources: `docs/blend-bridge.md`.
- Code: `src/poison/native/`, `safety/guard.py`, `scheduler/`, `store.py`,
  `runlock.py`; focused tests are named correspondingly.
- `uv run ruff check . && uv run ruff format --check . && uv run pytest`
- Read declared Python support and CI matrix before choosing version checks.
- For manual/browser tests use isolated `POISON_HOME`, never the default store.
- Stop for the next go-ahead after each verified increment. Keep chat updates
  short; put durable detail in files instead of replaying tool transcripts.
