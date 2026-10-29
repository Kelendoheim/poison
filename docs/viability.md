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
