# Poison design

Status: agreed direction. Milestones 1-3 and 4a are done; 4b remains pending.
Architecture choices that are expensive to reverse are recorded in
docs/decisions.md.

## Vision
Privacy tools minimize the data collected about you. Poison goes the other way:
it adds plausible, contradictory data so that what is collected about you is
worth less to buy, sell, and target. Data brokers and advertisers pay for
precision. Poison attacks precision.

One line: poison your personal data so it is less valuable to the people who
trade it, and prove that it worked.

## What "less valuable" means (success metrics)
A profile loses value when it is:
- inaccurate: inferred interests and segments do not match the real person;
- incoherent: contradictory signals (age band, life stage, hobbies) lower the
  confidence of segments;
- diluted: real signals are a smaller share of the total;
- unstable: segments churn, so they cannot be relied on over time.

The primary metric is measured on the user's own profile, not the personas:
- Truth profile: the user privately lists their real interests (local only).
- Profile shift: over time, compare what ad-tech appears to believe about the
  user's real browser (ad categories rendered, tracker-inferred topics, and
  optionally what the user exports from ad-preference dashboards or obtains via
  data-access requests) against the truth profile.
- Poison score: the drop in precision of inferred interests vs. the truth
  profile, plus segment churn. Higher means the user is worth less as a target.

## Two modes
### Blend mode (core of the vision)
Noise flows into the user's real browser profile, so the user's own cookie and
tracker profile absorbs interests that are not theirs.
- Delivered as a browser extension (Firefox first, Chromium second) that opens
  low-volume background tabs following session plans from the Poison engine.
- The extension is a thin executor; the Python engine (personas, drift, safety,
  scheduling) remains the brain, connected via native messaging.
- Opt-in, with a hard daily cap and quiet hours.
- Risk disclosed up front: if the browser is signed in (e.g. Google), browsing
  noise lands on that account too. Plain browsing is far lower risk than
  automating account actions, but not zero, and the user's own recommendations
  will degrade. That degradation is the point, and the user chooses the dose.
- Never interacts with logged-in UI: no posting, liking, subscribing, buying.

### Household mode (safe default and foundation)
Personas browse in dedicated browser profiles on the user's machine and network,
never signed in. Trackers and identity graphs see more people in the household.
- Driven by Playwright using the user's installed Chrome or Edge (channel
  "chrome" / "msedge"). The user's real profile is never opened or read.
- Fingerprint entanglement by design: same machine and browser binary as the
  user and conservative window sizes, so fingerprint-based trackers tend to
  merge persona activity into the user's device identity.
- Dedicated profiles avoid directly using the user's signed-in sessions;
  IP/device linkage and site-side behavior still carry risk.

Both modes draw from the same persona engine, aiming for coherent activity
rather than random clicks. Coherence alone does not establish resistance to
bot filtering or identity separation. Firefox's cookie partitioning and
background-tab throttling further constrain blend mode; protections stay on.
See docs/blend-bridge.md for sources, limits, and the staged implementation.

## Non-goals
- No ad interaction. No posting, account creation, purchases, or form
  submission beyond search boxes.
- No central server contacted per user.
- Poison does not touch deterministic identifiers (email, phone) or offline
  broker records (name, address, purchases, public records).

## Threat model and safety
Accounts: household personas are never signed in. Blend mode browses only; it
never interacts with account features.

IP reputation: automated traffic from a home IP can earn that IP CAPTCHAs
everywhere, punishing the real user. Mitigations:
- low volume with a daily page budget (default: Low);
- human pacing (dwell, scroll, reading time, idle gaps);
- real browsers: headed in household mode, the real profile in blend mode;
- light use of search engines, the most aggressive bot detectors;
- automatic back-off on CAPTCHA / challenge pages, household-wide cooldown.
A believable housemate beats a hyperactive one.

Reputation: noise from the user's IP and profile reflects on the user. A topic
denylist (health, legal, adult, gambling, weapons, financial distress, politics,
religion, etc.) is enforced at persona generation and at navigation time.

Distribution: Google has removed obfuscation extensions (AdNauseam, TrackMeNot)
from the Chrome Web Store. Plan for Firefox Add-ons first and signed
sideloading for Chromium.

Web etiquette: robots.txt respected, per-domain rate limits, kill switch.

## Personas
A household of 2 to 4 coherent people (default 3), generated locally.

Schema (persona.json):
    id, display_name (local only), seed
    created_at, retire_at                 # staggered across the household
    demographics: age_band, locale, timezone (shared by the household)
    interests: [{topic, weight, drift_rate}]
    habits:
      archetype: early_bird | office | night_owl | weekender
      active_hours: per-weekday list of [start_hour, end_hour) windows
      session_minutes, pages_per_session, dwell_seconds: distributions
      search_style: terse | conversational | typo_prone
    device: viewport (window size); UA comes from the real browser, never spoofed

Invariants:
- Locale, timezone, and viewport never change during a persona's life.
- Interests drift gradually (mean-reverting); weights stay normalized.
- Behavior is a pure function of (persona, seed, date) for reproducibility.
- No denylisted topic is ever assigned.
- Household personas are diverse: limited interest overlap, distinct archetypes.

Lifecycle: create -> active (interests drift over weeks) -> retire -> replace.
Retirements are staggered so the household never turns over at once.

Generation: rule-based generator (default, no network, no LLM), plus an
optional LLM generator later (local model or user's own API key). Both draw
from a signed, pull-only feed so two installs never produce matching people.

## Feed (pull-only)
Static manifest published via GitHub Releases, signed (ed25519/minisign).
Contents: topic taxonomy, per-topic site and query seeds, trait distributions.
Plain GET, no identifiers, long refresh interval. v1 ships a built-in taxonomy.

## Measurement
- Tracker ledger: per persona and for the real profile, which third-party
  tracker/ad-tech domains observed it (network requests classified with a
  public tracker list).
- Ad drift: ads rendered are recorded view-only (never clicked) and categorized
  over time, for persona profiles and (blend mode) the real profile.
- Poison score: profile shift of the real user vs. the truth profile (above).

## Evaluation harness (research layer)
Question: can an adversary separate the noise from the real user?
- Features: temporal histograms, inter-session gaps, topic entropy, domain mix,
  session shape.
- Adversaries: logistic regression, gradient boosting; sequence models later.
- Metrics: AUC (target near 0.5), per-feature leakage ranking used to tune the
  generator. Real-user logs only with explicit consent, kept local.
Together with the poison score this answers both halves: did the noise land,
and can it be filtered back out?

## Architecture: one engine, several faces
    poison core    personas, behavior, safety, scheduler, ledger, scoring
         |
    poison daemon  background service; owns state; local API on 127.0.0.1
      /        |                 \
    CLI    Simple app            Blend extension (native messaging)
           (pywebview + tray)    Household driver (Playwright profiles)

- CLI (Typer): init, start, stop, status, personas, ledger, score, pause,
  run --foreground.
- Simple app: first-run wizard (plain language, consent, mode, household size,
  activity Low/Medium/High, quiet hours, truth profile), tray Pause/Resume,
  status line like "3 housemates active today, 41 trackers fed".
- Local API hardening: loopback only, per-install random token, Origin/Host
  checks against DNS rebinding.
- Autostart per OS: Task Scheduler (Windows), launchd (macOS), systemd user
  unit or XDG autostart (Linux).

## Distribution
- v1: pipx / uv tool install; extension via Firefox Add-ons and sideload.
- Later: native installers built in GitHub Actions (PyInstaller or Briefcase).
  Code signing added once there are users; unsigned betas first.

## Modules (src/poison/)
    personas/   schema, taxonomy, generator, drift, lifecycle, storage   [done]
    safety/     denylist, robots, challenge [done]; limits, kill switch, guard
    behavior/   session planner, topic site catalog (shared by both modes)   [done]
    browser/    Playwright driver, link chooser, profiles (household mode)   [done]
    store.py    SQLite event log; the ledger budgets are derived from
    config.py   settings: mode, activity level, quiet hours, limits
    urls.py     registrable domain / same-site helpers
    runlock.py  one session at a time per install
    extension/  blend-mode WebExtension + native messaging host
    scheduler/  scheduling, budgets, quiet hours
    ledger/     tracker ledger, ad drift
    score/      truth profile, poison score
    feed/       signed feed fetch/verify
    daemon/     local API
    ui/         dashboard, tray, wizard
    eval/       detectability harness
    cli.py

## Milestones
1. Persona engine: schema, taxonomy, denylist, generator, drift, lifecycle,
   storage, CLI, tests, CI. [done]
2. Session planner + Playwright driver + one paced household session. [done]
3. Safety layer (robots, rate limits, challenge back-off) + scheduler + budgets. [done]
   Two steps:
   3a. Foundations: SQLite event store, settings (mode, activity level, quiet
       hours, limits), run lock, per-domain rate limits, pause/stop switch, and
       one composed Guard the driver obeys. [done]
   3b. Scheduler: pure `day_plan()` and `due_now()` over persona active hours,
       household daily budgets and quiet hours, with no catch-up bursts;
       `poison run` executes at most one slot, `poison run --watch` checks in
       the foreground, and `poison next` previews. Restart-safe at-most-once
       attempts, household civil dates, DST boundaries, and live configuration
       reload. No background service installed. [done]
4. Blend extension MVP (Firefox): background tabs from session plans, native
   messaging, daily cap.
   4a. Read-only native bridge: bounded framed JSON, fixed Firefox add-on ID,
       version handshake, shared Guard/budget status and schedule preview;
       standalone executable, manifest generator, process-level tests. No
       automatic registration, browser permissions, browsing or application-state
       mutations. SQLite coordination sidecars may change during inspection. [done]
   4b. Opt-in Firefox executor and native authorization/receipt lifecycle,
       including redirect/action blocking, tab ownership, challenge stop,
       shared caps/lock, and real-browser integration. [pending]
5. Measurement: tracker ledger, ad drift, truth profile, poison score.
6. Daemon + local API + dashboard.
7. Simple app: pywebview, tray, first-run wizard, autostart.
8. Eval harness v1.
9. Signed feed, optional LLM generator, Chromium extension, installers.

## Open questions
- LLM backend default (local vs user API key).
- Tracker list source and license (e.g. DuckDuckGo Tracker Radar, EasyPrivacy).
- Ad-category classifier for ad drift (rules vs small local model).
