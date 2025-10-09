"""Simple on-disk HTTP cache."""
from __future__ import annotations

import hashlib
import json
import logging
import time
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Optional

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class CacheEntry:
    url: str
    path: Path
    created: float

    @property
    def age(self) -> timedelta:
        return timedelta(seconds=time.time() - self.created)


class HtmlCache:
    def __init__(self, directory: Path, ttl: timedelta) -> None:
        self.directory = directory
        self.ttl = ttl
        self.directory.mkdir(parents=True, exist_ok=True)

    def _key(self, url: str) -> Path:
        digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
        return self.directory / f"{digest}.json"

    def get(self, url: str) -> Optional[str]:
        path = self._key(url)
        if not path.exists():
            return None
        try:
            data = json.loads(path.read_text())
        except json.JSONDecodeError:
            LOGGER.warning("cache-corrupt", extra={"url": url, "path": str(path)})
            return None
        entry = CacheEntry(url=url, path=path, created=data.get("created", 0))
        if entry.age > self.ttl:
            LOGGER.info("cache-expired", extra={"url": url})
            return None
        return data.get("content")

    def set(self, url: str, content: str) -> None:
        path = self._key(url)
        payload = {"url": url, "created": time.time(), "content": content}
        path.write_text(json.dumps(payload))


__all__ = ["HtmlCache"]
