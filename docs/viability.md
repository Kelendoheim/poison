# Viability notes

## Shared-household / library persona model
Strong fit. Many real homes share one IP (NAT), so extra browsers on it look
normal. Identity graphs key on hashed email, cookie, device ID, and household
IP/postal address, so the household layer is where noise lands.

Design modes:
- Library mode: clean ephemeral profile per session, no logins. Pollutes
  IP-level and per-cookie profiles; never touches the user's own cookie jar.
- Family mode: persistent per-persona profiles on the same IP. Looks like
  housemates; each persona accrues its own consistent cookie profile.
- Shared-device mode (mixing into the user's own browser): strongest dilution
  of the user's cookie profile, but risky (pollutes real recommendations, and
  interacts with logged-in accounts). Opt-in only, if at all.

Limit: logged-in profiles (Google/Meta accounts) and deterministic IDs (email,
phone) are keyed to the account, so persona noise does not dilute them.

## Ad clicking with later review
Not a safe fix. Google defines invalid clicks as clicks that "don't represent
a genuine interest in your business", and invalid traffic as anything that may
artificially inflate advertiser costs, accidental or intentional. Automated
clicks fail that test at click time; reviewing them afterward does not create
genuine interest. Risks: policy bans, detection that discards the session
(noise then useless), and civil/fraud exposure if run at scale.
Safer alternatives: view-only ad impressions (ads loaded and viewable, no
click), and landing-page reads for ads that a human operator explicitly
selects (human-in-the-loop, real interest). Decision: off by default.
Source: https://support.google.com/google-ads/answer/42995
