"""HTTP fetching utilities with caching and politeness."""
from __future__ import annotations

import asyncio
import logging
import random
import time
from dataclasses import dataclass
from typing import Dict
from urllib.parse import urlparse

import requests
from playwright.async_api import async_playwright

from .cache import HtmlCache

LOGGER = logging.getLogger(__name__)
DEFAULT_USER_AGENT = "refurb-arb/0.1 (+https://github.com/)"


@dataclass(slots=True)
class FetchResult:
    url: str
    content: str
    from_cache: bool
    elapsed_ms: float


class RateLimiter:
    def __init__(self, base_delay: tuple[float, float] = (1.0, 3.0)) -> None:
        self.base_delay = base_delay
        self._next_allowed: Dict[str, float] = {}

    async def wait(self, domain: str) -> None:
        now = time.time()
        wait_until = self._next_allowed.get(domain, now)
        if wait_until > now:
            await asyncio.sleep(wait_until - now)
        delay = random.uniform(*self.base_delay)
        self._next_allowed[domain] = time.time() + delay


class HttpClient:
    def __init__(
        self,
        cache: HtmlCache,
        use_playwright: bool = True,
        headless: bool = True,
        user_agent: str = DEFAULT_USER_AGENT,
    ) -> None:
        self.cache = cache
        self.use_playwright = use_playwright
        self.headless = headless
        self.user_agent = user_agent
        self.rate_limiter = RateLimiter()

    async def fetch(self, url: str) -> FetchResult:
        cached = self.cache.get(url)
        if cached is not None:
            LOGGER.info("fetch", extra={"url": url, "from_cache": True})
            return FetchResult(url=url, content=cached, from_cache=True, elapsed_ms=0.0)

        parsed = urlparse(url)
        start = time.time()
        await self.rate_limiter.wait(parsed.netloc)

        if self.use_playwright:
            content = await self._fetch_playwright(url)
        else:
            LOGGER.warning("playwright-disabled", extra={"url": url})
            content = await asyncio.get_event_loop().run_in_executor(None, self._fetch_requests, url)
        elapsed = (time.time() - start) * 1000
        self.cache.set(url, content)
        LOGGER.info("fetch", extra={"url": url, "from_cache": False, "elapsed_ms": round(elapsed, 1)})
        return FetchResult(url=url, content=content, from_cache=False, elapsed_ms=elapsed)

    async def _fetch_playwright(self, url: str) -> str:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=self.headless)
            context = await browser.new_context(user_agent=self.user_agent)
            page = await context.new_page()
            await page.goto(url, wait_until="networkidle")
            content = await page.content()
            await browser.close()
            return content

    def _fetch_requests(self, url: str) -> str:
        headers = {"User-Agent": self.user_agent}
        session = requests.Session()
        delay = 1.0
        for attempt in range(5):
            try:
                response = session.get(url, headers=headers, timeout=20)
                response.raise_for_status()
                return response.text
            except Exception as exc:
                delay *= 2
                sleep_for = delay + random.uniform(0, 1)
                LOGGER.warning(
                    "http-retry",
                    extra={"url": url, "attempt": attempt + 1, "error": str(exc), "sleep": round(sleep_for, 2)},
                )
                time.sleep(sleep_for)
        raise RuntimeError(f"Failed to fetch {url} after retries")


__all__ = ["HttpClient", "FetchResult"]
