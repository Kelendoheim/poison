"""URL helpers shared by the link chooser and the rate limiter.

`site_of` approximates the registrable domain (eTLD+1) without a public suffix
list: good enough to group www.example.co.uk with example.co.uk for rate limits
and same-site checks. Confined here so a real PSL can replace it later.
"""

from __future__ import annotations

import ipaddress
from urllib.parse import urldefrag, urljoin, urlsplit

# Second-level labels that act as suffixes under a two-letter TLD
# (example.co.uk, example.com.au, example.ne.jp).
_SECOND_LEVEL = frozenset(
    {"co", "com", "org", "net", "ac", "gov", "edu", "or", "ne", "go", "in", "mil", "sch"}
)


def host_of(url: str) -> str:
    return (urlsplit(url).hostname or "").lower().strip(".")


def site_of(host: str) -> str:
    """Approximate registrable domain (eTLD+1)."""
    host = host.lower().strip(".")
    try:
        ipaddress.ip_address(host)
        return host
    except ValueError:
        pass
    labels = host.split(".")
    if len(labels) <= 2:
        return host
    if len(labels[-1]) == 2 and labels[-2] in _SECOND_LEVEL:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def site_of_url(url: str) -> str:
    return site_of(host_of(url))


def same_site(a: str, b: str) -> bool:
    return site_of(host_of(a)) == site_of(host_of(b))


def normalize(href: str, base: str) -> str:
    return urldefrag(urljoin(base, href.strip()))[0]
