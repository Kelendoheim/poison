# Poison design (v1)

Status: agreed direction. Code follows the milestones below.

## Pitch
Poison gives your household imaginary roommates, and shows you what the
trackers believe about them.

## Goals
- Run on the user's own device and home network, so the noise attaches to the
  user's household and device in identity graphs ("Frankenstein twin").
- Target the layer that is actually bought and sold: third-party trackers,
  pixels, ad-tech cookies, RTB data, and probabilistic identity graphs.
- Never put the user's accounts or IP reputation at risk.
- Prove the effect (tracker ledger, ad drift) and measure detectability (eval).
- Usable from a CLI and from a simple app for non-technical users.

## Non-goals (v1)
- No logins, ever. No ad interaction. No account creation, purchases, or form
  submission beyond search boxes.
- No central server contacted per user.
- No claim to dilute first-party account profiles (Google/Meta keep those
  in-house) or deterministic identifiers (email, phone).

## Threat model and safety
Account safety: personas are never signed in; the persona profile never holds
credentials. Nothing to flag.

IP reputation: automated traffic from a home IP can earn that IP CAPTCHAs
everywhere, punishing the real user. Mitigations:
- low volume with a daily page budget per household (default: Low);
- human pacing (dwell, scroll, reading-time distributions, idle gaps);
- headed browser (real installed Chrome/Edge), not headless;
- light use of search engines, which are the most aggressive bot detectors;
- automatic back-off on CAPTCHA / challenge pages, with household-wide cooldown.
A believable housemate beats a hyperactive one.

Reputation: noise from the user's IP still reflects on the user. A topic
denylist (health, legal, adult, financial distress, weapons, extremist politics
or religion, etc.) is enforced at persona generation and at navigation time.

Web etiquette: robots.txt respected, per-domain rate limits, kill switch.

## Where it runs
- User's own machine; user's installed Chrome or Edge via Playwright
  (channel "chrome" / "msedge"). Firefox is out for v1: Playwright drives a
  patched Firefox build, not the user's install.
- Each persona gets its own dedicated browser profile directory. The user's
  real profile is never opened or read.
- Twin entanglement: same IP and machine as the user, so probabilistic graphs
  tend to merge personas with the household; separate cookie jars keep the
  user's own browsing usable.

## Personas
A household of 2 to 4 coherent people (default 3), generated locally.

Schema (persona.json):
    id, display_name (local only), seed
    created_at, retire_at                 # staggered across the household
    demographics: age_band, locale, timezone
    interests: [{topic, weight, drift_rate}]
    habits:
      archetype: early_bird | office | night_owl | weekender
      active_hours: per-weekday list of [start_hour, end_hour) windows
      session_minutes, pages_per_session, dwell_seconds: distributions
      search_style: terse | conversational | typo_prone
    device: viewport (window size); UA comes from the real browser, never spoofed

Invariants:
- Locale, timezone, and viewport never change during a persona's life.
- Interests drift gradually; weights stay normalized.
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

## Proof of poison
- Tracker ledger: per persona, which third-party tracker/ad-tech domains
  observed it (from network requests, classified with a public tracker list).
- Ad drift: ads rendered to each persona are recorded view-only (never clicked)
  and categorized over time. Drift toward the persona's interests is evidence
  that ad-tech has accepted the persona.

## Evaluation harness (research layer, not end-user UI)
Question: can an adversary separate persona traffic from the real user's?
- Features: temporal histograms, inter-session gaps, topic entropy, domain mix,
  session shape.
- Adversaries: logistic regression, gradient boosting; sequence models later.
- Metrics: AUC (target near 0.5), per-feature leakage ranking used to tune the
  generator. Real-user logs only with explicit consent, kept local.

## Architecture: one engine, two faces
    poison core    personas, behavior, browser driver, scheduler, safety, ledger
         |
    poison daemon  background service; owns state; local API on 127.0.0.1
       /      \
    CLI        Simple app (local dashboard in a pywebview window + tray icon)

- CLI (Typer): init, start, stop, status, personas, ledger, pause, run --foreground.
- Simple app: first-run wizard (plain language, consent, household size,
  activity Low/Medium/High, quiet hours), tray Pause/Resume, status line like
  "3 housemates active today, 41 trackers fed".
- Local API hardening: loopback only, per-install random token, Origin/Host
  checks against DNS rebinding.
- Autostart per OS: Task Scheduler (Windows), launchd (macOS), systemd user unit
  or XDG autostart (Linux).

## Distribution
- v1: pipx / uv tool install.
- v1.x: native installers built in GitHub Actions (PyInstaller or Briefcase).
  Code signing (Apple notarization, Windows signing) added once there are users;
  unsigned betas first.

## Modules (src/poison/)
    personas/   schema, taxonomy, generator, lifecycle/drift, storage
    safety/     denylist, robots, rate limits, challenge detection, kill switch
    behavior/   session planner
    browser/    Playwright driver, profile manager
    scheduler/  household scheduling, budgets, quiet hours
    ledger/     tracker ledger, ad drift
    feed/       signed feed fetch/verify
    daemon/     local API
    ui/         dashboard, tray, wizard
    eval/       detectability harness
    cli.py

## Milestones
1. Project skeleton, persona schema, taxonomy + denylist, rule-based household
   generator with drift, storage, CLI (init/personas/show), tests, CI.
2. Browser driver + profile manager + one persona session (headed, paced).
3. Safety layer (robots, rate limits, challenge back-off) + scheduler + budgets.
4. Tracker ledger + ad drift recording.
5. Daemon + local API + dashboard.
6. pywebview app, tray, first-run wizard, autostart.
7. Eval harness v1.
8. Signed feed, optional LLM generator, installers.

## Open questions
- LLM backend default (local vs user API key) for milestone 8.
- Tracker list source and license (e.g. DuckDuckGo Tracker Radar, EasyPrivacy).
