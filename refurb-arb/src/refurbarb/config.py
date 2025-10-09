"""Application configuration and CLI argument handling."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path
from typing import Iterable, List, Optional


DEFAULT_APPLE_CATEGORIES = {
    "mac": "/shop/refurbished/mac",
    "ipad": "/shop/refurbished/ipad",
    "iphone": "/shop/refurbished/iphone",
    "watch": "/shop/refurbished/watch",
    "apple-tv": "/shop/refurbished/appletv",
    "accessories": "/shop/refurbished/accessories",
}

DEFAULT_EXCLUDE_KEYWORDS = [
    "for parts",
    "icloud",
    "esn",
    "bad imei",
    "crack",
    "as-is",
    "demo",
]

EBAY_CONDITION_MAP = {
    "used": "3000",
    "seller_refurb": "2500",
    "mfr_refurb": "2000",
}


@dataclass(slots=True)
class ProductQuery:
    query: str
    category: Optional[str] = None


@dataclass(slots=True)
class AppConfig:
    """Runtime configuration for the arbitrage analysis."""

    apple_base_url: str = "https://www.apple.com"
    ebay_base_url: str = "https://www.ebay.com"
    robots_cache_ttl: timedelta = timedelta(hours=6)
    html_cache_dir: Path = Path(".cache")
    html_cache_ttl: timedelta = timedelta(hours=24)
    exclude_keywords: List[str] = field(default_factory=lambda: DEFAULT_EXCLUDE_KEYWORDS.copy())
    target_margin: float = 80.0
    fee_rate: float = 0.132
    ship_cost: float = 18.0
    days: int = 30
    max_pages: int = 3
    use_playwright: bool = True
    headless: bool = True
    ignore_robots: bool = False
    country: str = "US"
    condition: str = "any"
    from_file: Optional[Path] = None
    query: Optional[str] = None

    def effective_queries(self, products_file: Optional[Path] = None) -> List[ProductQuery]:
        """Return search queries from CLI input and optional YAML file."""

        import yaml

        queries: List[ProductQuery] = []
        if self.query:
            queries.append(ProductQuery(query=self.query))
        file_path = products_file or self.from_file
        if file_path:
            data = yaml.safe_load(Path(file_path).read_text())
            if not isinstance(data, list):
                raise ValueError("products YAML must be a list of mappings")
            for item in data:
                if isinstance(item, dict) and item.get("query"):
                    queries.append(
                        ProductQuery(query=str(item["query"]), category=item.get("category"))
                    )
        if not queries:
            raise ValueError("No queries provided. Use --query or --from-file.")
        return queries

    def condition_code(self) -> Optional[str]:
        """Return the eBay condition code for filtering."""

        if self.condition == "any":
            return None
        try:
            return EBAY_CONDITION_MAP[self.condition]
        except KeyError as exc:
            valid = ", ".join(sorted(EBAY_CONDITION_MAP))
            raise ValueError(f"Invalid condition '{self.condition}'. Valid: {valid}") from exc

    def apple_category_path(self, category: str) -> str:
        if category not in DEFAULT_APPLE_CATEGORIES:
            raise ValueError(f"Unsupported category '{category}'")
        return DEFAULT_APPLE_CATEGORIES[category]

    def exclude_filter(self, title: str) -> bool:
        lowered = title.lower()
        return any(bad in lowered for bad in self.exclude_keywords)


def build_arg_parser() -> "argparse.ArgumentParser":
    import argparse

    parser = argparse.ArgumentParser(description="Estimate arbitrage spreads for Apple refurbs")
    parser.add_argument("--query", help="Free-form product query")
    parser.add_argument("--from-file", type=Path, help="YAML file with product queries")
    parser.add_argument("--days", type=int, default=30, help="Look-back window in days for eBay sales")
    parser.add_argument("--target-margin", type=float, default=80.0, help="Target profit margin in USD")
    parser.add_argument("--fee-rate", type=float, default=0.132, help="Marketplace fee rate (0-1)")
    parser.add_argument("--ship-cost", type=float, default=18.0, help="Estimated outbound shipping cost")
    parser.add_argument("--country", default="US", help="Apple store country code")
    parser.add_argument(
        "--condition",
        choices=["any", "used", "seller_refurb", "mfr_refurb"],
        default="any",
        help="Filter eBay sales by item condition",
    )
    parser.add_argument("--max-pages", type=int, default=3, help="Maximum eBay pagination depth")
    parser.add_argument("--no-playwright", action="store_true", help="Disable Playwright usage")
    parser.add_argument("--headless", dest="headless", action="store_true", default=True)
    parser.add_argument("--no-headless", dest="headless", action="store_false")
    parser.add_argument("--ignore-robots", action="store_true", help="Ignore robots.txt directives")
    return parser


def config_from_args(args: Iterable[str] | None = None) -> AppConfig:
    import argparse

    parser = build_arg_parser()
    ns = parser.parse_args(args=args)
    cfg = AppConfig()
    cfg.query = ns.query
    cfg.from_file = ns.from_file
    cfg.days = ns.days
    cfg.target_margin = ns.target_margin
    cfg.fee_rate = ns.fee_rate
    cfg.ship_cost = ns.ship_cost
    cfg.country = ns.country
    cfg.condition = ns.condition
    cfg.max_pages = ns.max_pages
    cfg.use_playwright = not ns.no_playwright
    cfg.headless = ns.headless
    cfg.ignore_robots = ns.ignore_robots
    return cfg


__all__ = ["AppConfig", "ProductQuery", "config_from_args", "build_arg_parser", "DEFAULT_APPLE_CATEGORIES"]
