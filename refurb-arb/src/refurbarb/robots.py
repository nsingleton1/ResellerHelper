"""Robots.txt handling."""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import timedelta
from typing import Dict, Tuple
from urllib.robotparser import RobotFileParser

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class RobotsStatus:
    allowed: bool
    url: str
    from_cache: bool


class RobotsCache:
    def __init__(self, ttl: timedelta) -> None:
        self.ttl = ttl
        self._entries: Dict[str, tuple[float, RobotFileParser]] = {}

    def get(self, url: str) -> Tuple[RobotFileParser, bool]:
        now = time.time()
        entry = self._entries.get(url)
        if entry and now - entry[0] < self.ttl.total_seconds():
            return entry[1], True
        parser = RobotFileParser()
        parser.set_url(url)
        try:
            parser.read()
        except Exception as exc:  # pragma: no cover - network failure fallback
            LOGGER.warning("robots-fetch-failed", extra={"url": url, "error": str(exc)})
        self._entries[url] = (now, parser)
        return parser, False


def check_robots(robots_url: str, target_url: str, user_agent: str, cache: RobotsCache, ignore: bool = False) -> RobotsStatus:
    parser, from_cache = cache.get(robots_url)
    allowed = parser.can_fetch(user_agent, target_url) if parser.default_entry else True
    if not allowed and not ignore:
        LOGGER.warning("robots-disallow", extra={"url": target_url})
    return RobotsStatus(allowed=allowed or ignore, url=target_url, from_cache=from_cache)


__all__ = ["RobotsCache", "check_robots", "RobotsStatus"]
