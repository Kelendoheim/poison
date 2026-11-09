# Poison status

Updated 2026-11-09. Milestones 1 to 3 and 4a are complete; 4b (an opt-in
Firefox authorization and receipt lifecycle) is the next bounded piece of work.
Full blend mode and the poison score are designed but not implemented.

## What exists
Household persona engine with visible Chrome sessions; shared SQLite event
ledger, a single Guard (daily budgets, per-domain limits, cooldowns, pause,
challenge back-off), a kernel-backed session lock, and a deterministic scheduler
with at-most-once claims and no backlog replay. `run --watch` is foreground
only; no service is installed.

`poison-native` (4a) is a read-only Firefox native-messaging bridge: bounded
native-endian JSON frames (64 KiB), exact caller ID, safe error messages, and
`hello`, `status`, `next` requests only. The manifest command only prints JSON.
It does not register a host, install an add-on, or drive a browser. A preview
is never permission to navigate.

## Verified
- 266 tests pass on Linux (CPython 3.11 to 3.14); CI runs 3.11 to 3.13.
- Ruff check and format pass; sdist and wheel build.
- An installed wheel was exercised as a real subprocess: it answered native
  requests, rejected mutation, left household data byte-identical, and created
  no database or host registration.
- Manually tested on macOS with Chrome: a persona session logged three pages
  and exited normally.

## Not verified
- Integration with Firefox itself.
- Any measured effect on a real advertising profile. Poison makes no efficacy
  claim until a measurement milestone exists.
- A scheduled slot launching unattended on macOS.

## How this was built
Poison was developed with an AI coding assistant (Halcyon, running on the
Hermes agent framework) under the direction of Thomas D. Walsh (Dane). Dane set the scope, safety
limits, and decisions; the assistant wrote code and tests; every increment was
verified by tests, a real-artifact exercise, and an independent review before
commit. Commits are authored by the assistant account for that reason.

## Next
4b: design the opt-in Firefox authorization/receipt lifecycle sharing the same
Guard, budgets and lock; handle owned-tab cleanup, redirects, challenge stop and
disconnect behavior; test in isolated profiles before any supervised real-profile
run. See docs/design.md and docs/decisions.md.
