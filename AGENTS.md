# Poison: small-context agent entrypoint

Read `docs/STATUS.md` first. Do not reconstruct the project from old chats.

## Scope and safety
- Work one verified increment at a time; checkpoint and stop at its boundary.
- No feature work while paused. On resumption, do a read-only Git preflight and
  confirm the next scope from the user's current request.
- Preserve existing household/profile data. No forced init, profile deletion,
  add-on installation or everyday-browser access without explicit approval.
- On-device only. No ads, account actions, purchases or CAPTCHA solving.
- Keep browser protections enabled; do not claim effectiveness from page loads.

## Low-token workflow
- Read only this file and STATUS initially. Follow targeted links when needed:
  `docs/design.md` for scope, `docs/decisions.md` for architecture,
  `docs/blend-bridge.md` for native/Firefox work.
- Use bounded diffs/searches; exclude .venv and generated artifacts. Batch
  independent reads, keep test output to summaries, avoid repeated full reads.
- Default to one implementation context and one bounded independent review.
  Delegate only independent reasoning-heavy work; never recursive agent fan-out.
- Tests first; shared Guard, budgets, kernel lock and seeded scheduling remain
  authoritative. Never mistake a diagnostic result for navigation authorization.
- Before claiming completion: run lint/format/tests, exercise the real artifact,
  obtain independent review, then commit/push and read back the remote hash.
  Report remote CI separately from local checks.
- Update STATUS at every pause: implementation commit, verified evidence,
  pending checks, next bounded slice. Keep it brief, without transcript dumps.
