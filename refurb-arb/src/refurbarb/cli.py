"""Command line interface for refurb-arb."""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from urllib.parse import urlparse, urlunparse

from .apple_refurb import fetch_apple_data
from .config import AppConfig, ProductQuery, config_from_args
from .ebay_sold import fetch_sales
from .http_client import DEFAULT_USER_AGENT, HttpClient
from .report import QueryAnalysis, write_reports
from .robots import RobotsCache, check_robots
from .cache import HtmlCache

LOGGER = logging.getLogger(__name__)


class PoliteClient:
    def __init__(self, base_client: HttpClient, robots: RobotsCache, ignore_robots: bool) -> None:
        self.base_client = base_client
        self.robots = robots
        self.ignore_robots = ignore_robots

    async def fetch(self, url: str):
        self._ensure_allowed(url)
        return await self.base_client.fetch(url)

    def _ensure_allowed(self, url: str) -> None:
        parsed = urlparse(url)
        robots_url = urlunparse((parsed.scheme, parsed.netloc, "/robots.txt", "", "", ""))
        status = check_robots(robots_url, url, DEFAULT_USER_AGENT, self.robots, self.ignore_robots)
        if not status.allowed:
            raise RuntimeError(f"Robots.txt forbids access to {url}. Use --ignore-robots to override.")


async def run(cfg: AppConfig) -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if not cfg.use_playwright:
        LOGGER.warning("Playwright disabled; falling back to requests + BeautifulSoup.")
    html_cache = HtmlCache(cfg.html_cache_dir, cfg.html_cache_ttl)
    base_client = HttpClient(html_cache, use_playwright=cfg.use_playwright, headless=cfg.headless)
    polite_client = PoliteClient(base_client, RobotsCache(cfg.robots_cache_ttl), cfg.ignore_robots)

    analyses: list[QueryAnalysis] = []
    for query in cfg.effective_queries():
        LOGGER.info("processing-query", extra={"query": query.query})
        apple_listings = await fetch_apple_data(cfg, polite_client, query)
        ebay_sales = await fetch_sales(cfg, polite_client, query)
        analyses.append(QueryAnalysis(query=query, apple_listings=apple_listings, ebay_sales=ebay_sales))

    report_dir = Path("outputs")
    report_files = write_reports(analyses, report_dir, cfg.target_margin, cfg.fee_rate, cfg.ship_cost)
    LOGGER.info("report-written", extra={"csv": str(report_files.csv_path), "markdown": str(report_files.markdown_path)})


def main(argv: list[str] | None = None) -> None:
    cfg = config_from_args(argv)
    asyncio.run(run(cfg))


if __name__ == "__main__":  # pragma: no cover
    main()
