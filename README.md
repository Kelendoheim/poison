# Poison

Make your personal data worth less.

Privacy tools try to minimize what is collected about you. Poison goes the other
way: it adds plausible, contradictory data so the profile that brokers and
advertisers trade about you is less accurate, less coherent, and less valuable.
Then it measures whether that worked.

## Status
Milestone 3 done: paced sessions and deterministic scheduling run behind a
safety guard with daily budgets, per-domain rate limits, challenge back-off,
and a pause switch, all recorded in a local event log.
`poison next` previews proposals and `poison run` executes at most one due slot.
`poison run --watch` checks in the foreground; no background service is installed.
Blend mode and the poison score are still planned, not implemented. Milestone
4a is done: a read-only Firefox native-messaging bridge for diagnostics and
schedule preview, not browser execution or a finished add-on. See
docs/blend-bridge.md.

Python 3.11+, SQLite, Playwright; 266 tests. Developed with an AI coding
assistant under human direction; see docs/STATUS.md for how and for what is and
is not verified.

## How it works
- Personas: a small household of coherent, synthetic people with their own
  interests, schedules, and habits, generated locally and drifting over time.
- Blend mode (core): an opt-in browser extension mixes low-volume persona
  browsing into your real browser profile, so your own tracking profile absorbs
  interests that are not yours.
- Household mode (safe default): personas browse in dedicated profiles on your
  machine and network, never signed in, so trackers see more people at your address.
- Poison score: compares what ad-tech appears to believe about you with your real
  interests (kept local) to measure how much your profile has been degraded.

## Principles
- On-device. Nothing is sent to us.
- Browse-only: no ad interaction, no posting, no purchases, no account creation.
- Gentle: low volume, human pacing, per-domain rate limits, and CAPTCHA back-off
  to protect your IP reputation. One daily budget, three activity levels, and a
  pause switch that takes effect within one page.
- Topic denylist so personas never browse sensitive subjects on your behalf.
- One engine, several faces: CLI, simple desktop app, browser extension.

## Honest limits
Poison targets behavioral, ad-tech, and identity-graph data. It does not change
deterministic identifiers (email, phone) or offline broker records (name,
address, purchases, public records). Household browsing is a hypothesis, not
proof of profile dilution: separate cookies may remain separate, and plausible
personas do not guarantee that automation is indistinguishable from a person.
There is no measured efficacy claim until the real-profile measurement and
evaluation milestones are implemented.

## Try it on macOS (Apple silicon)
Needs Google Chrome installed, plus uv (`brew install uv`).

    git clone https://github.com/Kelendoheim/poison.git && cd poison
    uv sync --group dev
    uv run poison init                 # create a household of 3 housemates
    uv run poison personas             # who they are and what they are into today
    uv run poison session <Name> --dry-run   # see the plan, no browser
    uv run poison session <Name> --pages 3   # watch one persona browse in its own Chrome window
    uv run poison next                 # proposed times in the household timezone
    uv run poison run --dry-run         # check what is due and whether safety permits it
    uv run poison run                  # execute at most one due slot, then exit
    uv run poison run --watch          # check every 5 minutes until Ctrl-C (no service installed)
    uv run poison status               # what ran today, what is left in the budget, why it is idle
    uv run poison log                  # recent activity (--json for the raw event log)
    uv run poison pause                # stop everything; poison resume to continue
    uv run poison config --activity medium   # low | medium | high
    uv run pytest

Sessions use a dedicated Chrome profile per persona (never your own profile),
read pages at human pace, stay on-site and on-topic, respect robots.txt, skip
account/checkout pages and sensitive topics, and stop immediately on any CAPTCHA
or bot challenge. Every rule lives in one guard the browser obeys, and every
decision is recorded in a local SQLite event log that budgets are derived from
(`uv run poison where`). `poison stop --purge` pauses and erases every persona
browser profile. If a session is still closing, purge refuses deletion; retry
once it exits. Logs, household, and settings are retained.

## Native bridge diagnostics (development only)
`uv run poison native-manifest` prints a proposed Firefox host manifest as JSON.
It does not register the host, install an add-on, or open a browser. The separate
`poison-native` executable speaks framed JSON, not an interactive shell protocol;
its process and framing tests run with `uv run pytest tests/test_native_*.py`.

M4a has been exercised as a packaged subprocess. It has not been connected to
Firefox itself; installation, real-profile permissions and browsing belong to
M4b. Existing household Chrome sessions do not require this bridge.

## Scheduling behavior
- Daily household ceilings, not quotas: Low = 18 pages / 3 sessions, Medium =
  40 / 6, High = 80 / 10. Quiet hours default to 23:00–07:00 in the household
  timezone. Colliding or ineligible proposals are dropped, not rescheduled.
- A due slot may start up to 90 minutes late, but never beyond its active window
  or into quiet hours. Only the latest elapsed proposal is eligible; older slots
  cannot build a backlog. `poison next --day YYYY-MM-DD` previews another day.
- A scheduled attempt is consumed before launch, including refusals and browser
  failures. Restarting or resuming does not replay that slot. This intentionally
  prefers missing a little noise to generating duplicate traffic.
- `poison session <Name>` is an explicit manual run: quiet hours and session
  spacing do not apply, but budgets, pause, domain limits, and challenge back-off
  still do. Use `poison rotate` to replace retired housemates; watch mode picks
  up rotations and config changes on its next check.
- After upgrading, restart old Poison processes before starting a new runner;
  the new kernel-backed lock cannot coordinate with older versions' lease locks.
- Server/development use: `uv run playwright install chromium`, then pass
  `--browser chromium --headless --fast`. Headless/fast are smoke-test options,
  not a claim about residential effectiveness.

## Prior art
TrackMeNot, AdNauseam, Noiszy, Fauxx (Android), and Brunton & Nissenbaum,
"Obfuscation" (2015). See docs/prior-art.md.

## Roadmap
See docs/design.md for the full design and milestones.
