# Poison

Make your personal data worth less.

Privacy tools try to minimize what is collected about you. Poison goes the other
way: it adds plausible, contradictory data so the profile that brokers and
advertisers trade about you is less accurate, less coherent, and less valuable.
Then it measures whether that worked.

## Status
Milestone 2 done: one persona can run one paced browsing session. No scheduler yet.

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
- Gentle: low volume, human pacing, CAPTCHA back-off to protect your IP reputation.
- Topic denylist so personas never browse sensitive subjects on your behalf.
- One engine, several faces: CLI, simple desktop app, browser extension.

## Honest limits
Poison targets behavioral, ad-tech, and identity-graph data. It does not change
deterministic identifiers (email, phone) or offline broker records (name,
address, purchases, public records).

## Try it on macOS (Apple silicon)
Needs Google Chrome installed, plus uv (`brew install uv`).

    git clone git@github.com:helpful-HAL/Poison.git && cd Poison
    uv sync --group dev
    uv run poison init                 # create a household of 3 housemates
    uv run poison personas             # who they are and what they are into today
    uv run poison session <Name> --dry-run   # see the plan, no browser
    uv run poison session <Name> --pages 3   # watch one persona browse in its own Chrome window
    uv run pytest

Sessions use a dedicated Chrome profile per persona (never your own profile),
read pages at human pace, stay on-site and on-topic, respect robots.txt, skip
account/checkout pages and sensitive topics, and stop immediately on any CAPTCHA
or bot challenge. Everything is logged locally (`uv run poison where`).

## Prior art
TrackMeNot, AdNauseam, Noiszy, Fauxx (Android), and Brunton & Nissenbaum,
"Obfuscation" (2015). See docs/prior-art.md.

## Roadmap
See docs/design.md for the full design and milestones.
