"""Scrape Apple refurbished store listings."""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Iterable, List, Sequence
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .config import AppConfig, ProductQuery
from .http_client import HttpClient
from .parse_utils import parse_capacity, parse_price, top_n

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class AppleListing:
    title: str
    price: float
    url: str
    specs: str
    ram_gb: int | None
    storage_gb: int | None


def parse_listings(html: str, base_url: str) -> List[AppleListing]:
    soup = BeautifulSoup(html, "html.parser")
    tiles = soup.select("li.rf-refurb-producttile")
    listings: List[AppleListing] = []
    for tile in tiles:
        title_el = tile.select_one("h3.rf-refurb-producttile-header")
        price_el = tile.select_one("span.rf-refurb-producttile-price")
        link_el = tile.select_one("a.rf-refurb-producttile-anchor")
        specs_el = tile.select_one("ul.rf-refurb-producttile-list")
        if not (title_el and price_el and link_el):
            continue
        title = " ".join(title_el.get_text(" ", strip=True).split())
        price = parse_price(price_el.get_text(strip=True))
        url = urljoin(base_url, link_el.get("href"))
        specs = " ".join(specs_el.get_text(" ", strip=True).split()) if specs_el else ""
        ram, storage = parse_capacity(f"{title} {specs}")
        listings.append(AppleListing(title=title, price=price, url=url, specs=specs, ram_gb=ram, storage_gb=storage))
    return listings


async def fetch_category(client: HttpClient, base_url: str, path: str) -> List[AppleListing]:
    full_url = urljoin(base_url, path)
    result = await client.fetch(full_url)
    LOGGER.info("apple-category", extra={"url": full_url, "from_cache": result.from_cache, "elapsed_ms": result.elapsed_ms})
    return parse_listings(result.content, base_url)


def select_matches(listings: Sequence[AppleListing], query: ProductQuery) -> List[AppleListing]:
    normalized = query.query.lower().split()
    filtered = [
        item for item in listings if all(word in f"{item.title} {item.specs}".lower() for word in normalized)
    ]
    filtered.sort(key=lambda item: item.price)
    return top_n(filtered, 3)


async def fetch_apple_data(cfg: AppConfig, client: HttpClient, query: ProductQuery) -> List[AppleListing]:
    categories: Iterable[str]
    if query.category:
        categories = [cfg.apple_category_path(query.category)]
    else:
        categories = (
            cfg.apple_category_path("mac"),
            cfg.apple_category_path("ipad"),
            cfg.apple_category_path("iphone"),
            cfg.apple_category_path("watch"),
            cfg.apple_category_path("accessories"),
        )

    tasks = [fetch_category(client, cfg.apple_base_url, path) for path in categories]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    listings: List[AppleListing] = []
    for res in results:
        if isinstance(res, Exception):
            LOGGER.warning("apple-fetch-error", extra={"error": str(res)})
            continue
        listings.extend(res)
    return select_matches(listings, query)


__all__ = ["AppleListing", "fetch_apple_data", "parse_listings"]
