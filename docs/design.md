# Poison design (v1 draft)

Status: draft for review. No code yet.

## Goals
- Simulate several plausible, distinct people sharing one network (household or
  library model), browsing in real browsers.
- Make the noise hard to filter: coherent personas, human-like timing, per-client
  variation.
- Measure detectability with a built-in adversarial harness.

## Non-goals (v1)
- No ad interaction, no account creation, no logins, no purchases.
- No central server that clients call per-user.
- No claim to defeat deterministic identifiers (email, phone) or logged-in profiles.

## Persona schema (persona.json)
    id: uuid, generated locally
    created_at, retire_at
    demographics: age_band, locale, language, timezone (coarse, plausible)
    interests: [{topic, weight, drift_rate}]   # topic from taxonomy
    habits:
      active_hours: weekly schedule with jitter (circadian, weekend variance)
      session_length: distribution (minutes)
      pages_per_session: distribution
      dwell: per-page-type distribution
      search_style: terse | conversational | typo-prone
    device: viewport, user agent family, language headers (consistent with locale)
    sites: weighted allowlist drawn from feed, filtered by interests
    state: history summary, current topic, interest vector over time
Invariants: a persona never changes device or locale mid-life; interests drift
gradually; behavior is a pure function of (schema, seed, clock) for reproducibility.

## Lifecycle
create (LLM or rule-based generator, seeded locally) -> active (interests drift
over weeks) -> retire (stop activity) -> replacement generated. Staggered retirement
so the pool never rotates all at once.

## Isolation modes
- library: ephemeral profile per session, no persistence.
- family (default): persistent per-persona browser profile directory (own cookies,
  storage), same IP as the user.
- shared-device: opt-in, off by default; documented risks.
Profiles live under profiles/ (gitignored). Personas never read the user's real
browser profile.

## Modules (src/poison/)
    personas/    schema, generator (LLM + rule-based fallback), lifecycle
    behavior/    session planner: picks topic, sites, queries, dwell, scroll
    browser/     Playwright driver, profile manager, stealth/consistency checks
    scheduler/   runs personas by their active_hours, rate limits, global caps
    feed/        fetch + verify signed feed (taxonomies, site lists, distributions)
    safety/      robots.txt, per-domain rate limits, blocklist, kill switch
    eval/        harness (below)
    cli.py       poison init | run | status | rotate | eval

## Feed (pull-only)
Static, signed (minisign/ed25519) manifest published via GitHub Releases.
Contents: topic taxonomy, per-topic site/query seed lists, trait distributions.
Client verifies the signature, caches, and refreshes on a long interval. No
identifiers sent; the fetch is a plain GET. Generation happens locally, so two
clients with the same feed produce different personas.

## Safety
robots.txt respected, per-domain and global rate limits, skip login/checkout/
adult/illegal categories, no form submission beyond search, a visible kill switch,
and logs kept local only.

## Evaluation harness (the research contribution)
Question: can an adversary separate persona traffic from the real user's?
- Capture: log (timestamp, domain, path category, dwell) for real browsing (user-
  provided, consented, local) and for personas.
- Features: temporal (hour/day histograms, inter-session gaps), topical entropy,
  domain mix, session shape.
- Adversaries: baseline classifiers (logistic regression, gradient boosting) plus
  a sequence model later. Metrics: AUC, accuracy, and how far each persona
  feature (e.g. fixed intervals) leaks.
- Output: a report ranking which behavior features give the personas away, used
  to tune the generator. Target: AUC close to 0.5.

## Milestones
1. Persona schema + rule-based generator + tests.
2. One Playwright persona, one session, local logging.
3. Profile manager + family mode + scheduler + safety layer.
4. Eval harness v1 on synthetic and consented real logs.
5. Signed feed + LLM generator + lifecycle rotation.

## Open questions
- Proxy/IP strategy: none in v1 (shared-IP model needs none). Revisit.
- LLM backend: local model vs. user-supplied API key.
- Stealth: how much anti-bot-detection work is in scope.
