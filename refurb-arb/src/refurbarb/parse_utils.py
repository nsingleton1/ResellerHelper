"""Utility functions for parsing price, specs, and dates."""
from __future__ import annotations

import re
from datetime import datetime
from statistics import median
from statistics import quantiles
from typing import Iterable, List, Sequence, Tuple, TypeVar

PRICE_RE = re.compile(r"(?P<currency>[A-Za-z$£€¥]{0,3})\s?\$?(?P<value>[0-9,]+(?:\.[0-9]{2})?)")
RAM_RE = re.compile(r"(\d{1,3})\s?GB\s?(?:RAM)?", re.IGNORECASE)
STORAGE_RE = re.compile(r"(\d{1,4})\s?GB", re.IGNORECASE)
TB_RE = re.compile(r"(\d(?:\.\d)?)\s?TB", re.IGNORECASE)
SOLD_DATE_RE = re.compile(r"Sold\s+(?P<month>[A-Za-z]{3,9})\s+(?P<day>\d{1,2}),\s+(?P<year>\d{4})")
ENDED_DATE_RE = re.compile(r"Ended:\s+(?P<month>[A-Za-z]{3,9})\s+(?P<day>\d{1,2}),\s+(?P<year>\d{4})")


def parse_price(text: str) -> float:
    """Parse a currency string to float USD equivalent."""

    if not text:
        raise ValueError("empty price string")
    match = PRICE_RE.search(text.replace("\xa0", " "))
    if not match:
        raise ValueError(f"Could not parse price from '{text}'")
    value = match.group("value").replace(",", "")
    try:
        return float(value)
    except ValueError as exc:
        raise ValueError(f"Invalid numeric value in '{text}'") from exc


def parse_capacity(text: str) -> Tuple[int | None, int | None]:
    """Return (ram_gb, storage_gb) parsed from specs or title."""

    ram = None
    storage = None
    if match := RAM_RE.search(text):
        ram = int(match.group(1))
    if tb := TB_RE.findall(text):
        storage = int(float(tb[-1]) * 1024)
    else:
        candidates = [int(value) for value in STORAGE_RE.findall(text)]
        if candidates:
            if ram in candidates:
                # remove only first occurrence matching RAM capacity
                candidates.remove(ram)
            if candidates:
                storage = max(candidates)
            elif ram is not None:
                storage = ram
    return ram, storage


def parse_sold_date(text: str) -> datetime:
    """Parse eBay sold date text."""

    text = text.strip()
    for regex in (SOLD_DATE_RE, ENDED_DATE_RE):
        if match := regex.search(text):
            month = match.group("month")
            day = int(match.group("day"))
            year = int(match.group("year"))
            return datetime.strptime(f"{month} {day} {year}", "%b %d %Y")
    raise ValueError(f"Unrecognized sold date format: {text}")


def within_days(dt: datetime, days: int) -> bool:
    return (datetime.utcnow() - dt).days <= days


def remove_outliers(values: Sequence[float]) -> List[float]:
    """Remove outliers using IQR rule."""

    if not values:
        return []
    if len(values) < 4:
        return list(values)
    sorted_vals = sorted(values)
    q = quantiles(sorted_vals, n=4, method="inclusive")
    q1 = q[0]
    q3 = q[2]
    iqr = q3 - q1
    lower = q1 - 1.5 * iqr
    upper = q3 + 1.5 * iqr
    return [v for v in values if lower <= v <= upper]


def compute_quartiles(values: Sequence[float]) -> Tuple[float, float, float]:
    if not values:
        raise ValueError("Cannot compute quartiles of empty list")
    sorted_vals = sorted(values)
    q = quantiles(sorted_vals, n=4, method="inclusive")
    return (float(q[0]), float(median(sorted_vals)), float(q[2]))


def summarize_prices(values: Sequence[float]) -> Tuple[int, float, float, float]:
    cleaned = remove_outliers(list(values))
    if not cleaned:
        raise ValueError("No price data after outlier removal")
    p25, p50, p75 = compute_quartiles(cleaned)
    return len(cleaned), p25, p50, p75


T = TypeVar("T")


def top_n(items: Iterable[T], n: int = 3) -> List[T]:
    return list(x for _, x in zip(range(n), items))


__all__ = [
    "parse_price",
    "parse_capacity",
    "parse_sold_date",
    "within_days",
    "remove_outliers",
    "compute_quartiles",
    "summarize_prices",
    "top_n",
]
