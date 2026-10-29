# Poison

Persona-driven browser noise with a built-in adversarial evaluation harness.

Poison runs many distinct, coherent synthetic "people" in isolated real browsers.
Each persona has its own interests, schedule, and browsing style. The goal is to
dilute behavioral and ad-tech profiles, and to *measure* whether the noise can be
filtered back out.

## Status
Early design. Nothing runs yet.

## Scope (deliberate)
- Visit-and-browse only: page views, searches, reading, scrolling, dwell.
- No ad clicking (click fraud), no fake account creation, no purchases.
- Respect robots.txt and rate limits; favor large sites.

## Honest limits
Poison targets behavioral/ad-tech profiling. It does not affect deterministic
identifiers (email, phone, loyalty cards), purchase records, or public records.
Noise only helps if personas cannot be linked back to the real user (IP, device
fingerprint, accounts).

## Prior art
TrackMeNot, AdNauseam, Noiszy, Fauxx (Android), and Brunton & Nissenbaum,
"Obfuscation" (2015). See docs/prior-art.md.

## Roadmap
1. Persona schema + one Playwright persona
2. Isolated profile per persona + scheduler
3. Evaluation harness: classifier that tries to separate noise from real browsing
