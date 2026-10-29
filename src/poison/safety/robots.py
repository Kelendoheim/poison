"""robots.txt policy, fetched through the persona's own browser context."""

from __future__ import annotations

from collections.abc import Callable
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

# fetch(url) -> (status, text). Status 0 means a network error.
Fetcher = Callable[[str], tuple[int, str]]


class RobotsPolicy:
    def __init__(self, fetch: Fetcher, agent: str = "*") -> None:
        self._fetch = fetch
        self._agent = agent
        self._cache: dict[str, RobotFileParser] = {}

    def allowed(self, url: str) -> bool:
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        parser = self._cache.get(origin)
        if parser is None:
            parser = self._load(origin)
            self._cache[origin] = parser
        return parser.can_fetch(self._agent, url)

    def _load(self, origin: str) -> RobotFileParser:
        parser = RobotFileParser()
        status, text = self._fetch(f"{origin}/robots.txt")
        if 200 <= status < 300:
            parser.parse(text.splitlines())
        else:
            # Missing or unreachable robots.txt: allowed (standard crawler behavior).
            parser.parse([])
        return parser
