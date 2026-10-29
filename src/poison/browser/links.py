"""Choosing the next link like a person would: on-site, on-topic, never into accounts."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence
from random import Random
from urllib.parse import urlsplit

from poison.safety.denylist import DEFAULT_DENYLIST, Denylist
from poison.urls import normalize, same_site

BLOCKED_PATH = re.compile(
    r"(log-?in|sign-?in|sign-?up|sign-?out|log-?out|register|account|profile|"
    r"cart|basket|checkout|order|subscribe|subscription|newsletter|password|"
    r"gift|redeem|redemption|voucher|coupon|pricing|renew|unsubscribe|"
    r"auth|oauth|sso|wp-admin|admin|donate|apply|contact|feedback|"
    r"privacy|terms|cookie|legal|careers|jobs|advertis|sponsor|"
    r"share|print|mailto|tel:|javascript:)",
    re.I,
)
BLOCKED_EXT = (
    ".pdf", ".zip", ".exe", ".dmg", ".pkg", ".mp3", ".mp4", ".mov", ".jpg", ".jpeg",
    ".png", ".gif", ".webp", ".svg", ".xml", ".rss", ".json", ".doc", ".docx",
)  # fmt: skip


def is_navigable(url: str, base: str, denylist: Denylist = DEFAULT_DENYLIST) -> bool:
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        return False
    if not same_site(url, base):
        return False
    path = parts.path.lower()
    if path.endswith(BLOCKED_EXT):
        return False
    if BLOCKED_PATH.search(parts.path) or BLOCKED_PATH.search(parts.query):
        return False
    return not denylist.mentions_denied(f"{parts.path} {parts.query}")


def score(url: str, text: str, keywords: Iterable[str]) -> float:
    haystack = f"{text} {urlsplit(url).path}".lower().replace("-", " ").replace("_", " ")
    hits = sum(1 for k in keywords if k.lower() in haystack)
    words = len(text.split())
    # Article-like anchors (a few words) look like content; one-word nav links less so.
    shape = 1.0 if 3 <= words <= 14 else 0.4
    return shape * (1.0 + 3.0 * hits)


def choose_link(
    links: Sequence[tuple[str, str]],
    base: str,
    keywords: Iterable[str],
    visited: set[str],
    rng: Random,
    denylist: Denylist = DEFAULT_DENYLIST,
    allowed: Callable[[str], bool] | None = None,
) -> str | None:
    """Pick an on-site, on-topic link. `allowed` (e.g. robots.txt) filters candidates."""
    keywords = tuple(keywords)
    base_norm = normalize(base, base)
    candidates: dict[str, float] = {}
    for href, text in links:
        url = normalize(href, base)
        if url == base_norm or url in visited or url in candidates:
            continue
        if denylist.mentions_denied(text) or not is_navigable(url, base, denylist):
            continue
        candidates[url] = score(url, text, keywords)
    urls = [u for u in candidates if allowed is None or allowed(u)]
    if not urls:
        return None
    return rng.choices(urls, weights=[candidates[u] for u in urls])[0]
