"""Detect bot challenges (CAPTCHA, WAF interstitials) so a session can back off.

Hitting a challenge means the site suspects automation. Pushing through would
risk the user's IP reputation, so the session stops instead.
"""

from __future__ import annotations

MARKERS: tuple[str, ...] = (
    "captcha",
    "are you a robot",
    "are you human",
    "verify you are human",
    "verifying you are human",
    "unusual traffic",
    "checking your browser",
    "just a moment",
    "attention required",
    "press & hold",
    "press and hold",
    "request blocked",
    "pardon our interruption",
    "access denied",
    "bot detection",
)


def looks_like_challenge(title: str, body_text: str, status: int | None) -> bool:
    title_l = (title or "").lower()
    body_l = (body_text or "").lower()
    if status == 429:
        return True
    # "captcha" alone in a title is ambiguous (articles about CAPTCHAs); phrases are not.
    if any(m in title_l for m in MARKERS if m != "captcha"):
        return True
    # Interstitials are short pages; long articles that mention "captcha" are not.
    if len(body_l) < 3000 and any(m in body_l for m in MARKERS):
        return True
    return status in (403, 503) and len(body_l) < 3000
