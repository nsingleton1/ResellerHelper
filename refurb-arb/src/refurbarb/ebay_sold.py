"""Scrape eBay sold/completed listings."""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, List
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from .config import AppConfig, ProductQuery
from .http_client import HttpClient
from .parse_utils import parse_price, parse_sold_date, top_n, within_days

LOGGER = logging.getLogger(__name__)

SEARCH_PATH = "https://www.ebay.com/sch/i.html"


@dataclass(slots=True)
class EbaySale:
    title: str
    url: str
    price: float
    sold_date: datetime


async def fetch_search_page(client: HttpClient, url: str) -> str:
    result = await client.fetch(url)
    LOGGER.info("ebay-search", extra={"url": url, "from_cache": result.from_cache, "elapsed_ms": result.elapsed_ms})
    return result.content


def build_search_url(query: ProductQuery, page: int, cfg: AppConfig) -> str:
    params = [f"_nkw={quote_plus(query.query)}", "LH_Sold=1", "LH_Complete=1", "_sacat=0", "_sop=13", f"_pgn={page}"]
    condition = cfg.condition_code()
    if condition:
        params.append(f"LH_ItemCondition={condition}")
    return f"{SEARCH_PATH}?{'&'.join(params)}"


def parse_search_results(html: str) -> List[tuple[str, str]]:
    soup = BeautifulSoup(html, "html.parser")
    items: List[tuple[str, str]] = []
    for li in soup.select("li.s-item"):
        if li.select_one("div.s-item__label--sponsored"):
            continue
        title_el = li.select_one("div.s-item__title")
        if not title_el:
            continue
        title = title_el.get_text(" ", strip=True)
        if title.lower().startswith("shop on ebay"):
            continue
        link_el = li.select_one("a.s-item__link")
        if not link_el:
            continue
        url = link_el.get("href")
        if not url:
            continue
        items.append((title, url))
    return items


def extract_price_and_date(html: str) -> tuple[float, datetime] | None:
    soup = BeautifulSoup(html, "html.parser")
    candidate_texts = []
    summary = soup.select_one("div#RightSummaryPanel")
    if summary:
        candidate_texts.append(summary.get_text(" ", strip=True))
    header = soup.select_one("div#mainContent")
    if header:
        candidate_texts.append(header.get_text(" ", strip=True))
    candidate_texts.append(soup.get_text(" ", strip=True))
    price = None
    sold_date = None
    for text in candidate_texts:
        if price is None:
            if "Sold" in text or "Price" in text:
                try:
                    price = parse_price(text)
                except ValueError:
                    pass
        if sold_date is None:
            try:
                sold_date = parse_sold_date(text)
            except ValueError:
                continue
        if price is not None and sold_date is not None:
            break
    if price is None or sold_date is None:
        return None
    return price, sold_date


async def fetch_detail(client: HttpClient, url: str) -> tuple[float, datetime] | None:
    result = await client.fetch(url)
    LOGGER.info("ebay-detail", extra={"url": url, "from_cache": result.from_cache, "elapsed_ms": result.elapsed_ms})
    return extract_price_and_date(result.content)


async def fetch_sales(cfg: AppConfig, client: HttpClient, query: ProductQuery) -> List[EbaySale]:
    tasks = []
    for page in range(1, cfg.max_pages + 1):
        url = build_search_url(query, page, cfg)
        tasks.append(fetch_search_page(client, url))
    pages = await asyncio.gather(*tasks, return_exceptions=True)

    sale_candidates: List[tuple[str, str]] = []
    for page_content in pages:
        if isinstance(page_content, Exception):
            LOGGER.warning("ebay-search-error", extra={"error": str(page_content)})
            continue
        sale_candidates.extend(parse_search_results(page_content))

    results: List[EbaySale] = []
    for title, url in sale_candidates:
        if cfg.exclude_filter(title):
            continue
        try:
            detail = await fetch_detail(client, url)
        except Exception as exc:
            LOGGER.warning("ebay-detail-error", extra={"url": url, "error": str(exc)})
            continue
        if not detail:
            continue
        price, sold_date = detail
        if not within_days(sold_date, cfg.days):
            continue
        results.append(EbaySale(title=title, url=url, price=price, sold_date=sold_date))
    return results


def summarize_recent_sales(sales: Iterable[EbaySale]) -> List[EbaySale]:
    sorted_sales = sorted(sales, key=lambda s: s.sold_date, reverse=True)
    return top_n(sorted_sales, 3)


__all__ = ["EbaySale", "fetch_sales", "summarize_recent_sales"]
