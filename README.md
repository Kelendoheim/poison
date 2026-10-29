# Poison

Persona-driven browser noise with a built-in adversarial evaluation harness.

Poison runs many distinct, coherent synthetic "people" in isolated real browsers.
Each persona has its own interests, schedule, and browsing style. The goal is to
dilute behavioral and ad-tech profiles, and to *measure* whether the noise can be
filtered back out.

## Status
Early design. Nothing runs yet.

## Concept
Poison runs a small household of imaginary roommates on your own computer and
home network. Each persona is a coherent, distinct person who browses in its own
dedicated browser profile on its own schedule. Trackers and identity graphs see
more people in your household, and your behavioral profile gets noisier.

## Principles (v1)
- On-device, using your installed Chrome or Edge. Your real profile is never touched.
- Never signed in: no accounts, so nothing to get flagged.
- Gentle by design: low volume, human pacing, back-off on CAPTCHAs, to protect
  your IP reputation.
- Browse-only: no ad interaction, no purchases, no form submission beyond search.
- Topic denylist so personas never browse sensitive subjects on your behalf.
- Proof, not hope: a tracker ledger and view-only ad-drift log show what the
  trackers believe about each persona.
- One engine, two faces: a CLI and a simple desktop app.

## Honest limits
Poison targets third-party tracking, ad-tech, and household-level identity
graphs. It does not dilute first-party account profiles (e.g. your Google
account) or deterministic identifiers such as email and phone.

## Prior art
TrackMeNot, AdNauseam, Noiszy, Fauxx (Android), and Brunton & Nissenbaum,
"Obfuscation" (2015). See docs/prior-art.md.

## Roadmap
See docs/design.md for the full design and milestones.
