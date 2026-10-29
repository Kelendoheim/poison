# Poison

Persona-driven browser noise with a built-in adversarial evaluation harness.

Poison runs many distinct, coherent synthetic "people" in isolated real browsers.
Each persona has its own interests, schedule, and browsing style. The goal is to
dilute behavioral and ad-tech profiles, and to *measure* whether the noise can be
filtered back out.

## Status
Early design. Nothing runs yet.

## Concept
Poison simulates *other plausible people* sharing the user's network, like a
family computer or a library terminal. The aim is a noisier household/IP-level
and cookie-level behavioral picture, not a fake copy of the user.

## Scope (current)
- Language: Python (Playwright). License: MIT.
- Browse-only by default: page views, searches, reading, scrolling, dwell.
- Ad clicking: off by default. Possible later as an opt-in module; see
  docs/viability.md for why it is legally and ethically fraught.
- No fake account creation, no purchases.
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
