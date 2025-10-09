"""Result aggregation and reporting."""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable, List

from .apple_refurb import AppleListing
from .config import ProductQuery
from .ebay_sold import EbaySale
from .fees import estimate_net_proceeds, margin_vs_target
from .parse_utils import summarize_prices, top_n


@dataclass(slots=True)
class QueryAnalysis:
    query: ProductQuery
    apple_listings: List[AppleListing]
    ebay_sales: List[EbaySale]

    def apple_min_price(self) -> float | None:
        if not self.apple_listings:
            return None
        return min(item.price for item in self.apple_listings)

    def sales_stats(self) -> tuple[int, float, float, float] | None:
        if not self.ebay_sales:
            return None
        prices = [sale.price for sale in self.ebay_sales]
        try:
            return summarize_prices(prices)
        except ValueError:
            return None


@dataclass(slots=True)
class ReportFiles:
    csv_path: Path
    markdown_path: Path


def _format_currency(value: float | None) -> str:
    if value is None:
        return ""
    return f"${value:,.2f}"


def _make_output_paths(base_dir: Path) -> ReportFiles:
    base_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    csv_path = base_dir / f"results_{stamp}.csv"
    md_path = base_dir / f"results_{stamp}.md"
    return ReportFiles(csv_path=csv_path, markdown_path=md_path)


def write_reports(results: Iterable[QueryAnalysis], output_dir: Path, target_margin: float, fee_rate: float, ship_cost: float) -> ReportFiles:
    report_files = _make_output_paths(output_dir)
    rows = []
    for result in results:
        stats = result.sales_stats()
        apple_price = result.apple_min_price()
        if not apple_price or not stats:
            continue
        count, p25, median_price, p75 = stats
        fees = estimate_net_proceeds(median_price, fee_rate, ship_cost)
        margin = margin_vs_target(fees.net_after_shipping, apple_price)
        decision = "BUY" if margin >= target_margin else "PASS"
        rows.append(
            {
                "query": result.query.query,
                "apple_min_price": apple_price,
                "sold_count": count,
                "p25": p25,
                "median": median_price,
                "p75": p75,
                "est_net_at_median": fees.net_after_shipping,
                "margin_vs_apple": margin,
                "decision": decision,
                "apple_urls": ", ".join(item.url for item in top_n(result.apple_listings, 3)),
                "ebay_urls": ", ".join(sale.url for sale in top_n(result.ebay_sales, 3)),
            }
        )

    with report_files.csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "query",
                "apple_min_price",
                "sold_count",
                "p25",
                "median",
                "p75",
                "est_net_at_median",
                "margin_vs_apple",
                "decision",
                "apple_urls",
                "ebay_urls",
            ],
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(row)

    with report_files.markdown_path.open("w", encoding="utf-8") as fh:
        fh.write("| query | apple_min_price | sold_count | p25 | median | p75 | est_net_at_median | margin_vs_apple | decision |\n")
        fh.write("| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n")
        for row in rows:
            fh.write(
                "| {query} | {apple} | {count} | {p25} | {median} | {p75} | {net} | {margin} | {decision} |\n".format(
                    query=row["query"],
                    apple=_format_currency(row["apple_min_price"]),
                    count=row["sold_count"],
                    p25=_format_currency(row["p25"]),
                    median=_format_currency(row["median"]),
                    p75=_format_currency(row["p75"]),
                    net=_format_currency(row["est_net_at_median"]),
                    margin=_format_currency(row["margin_vs_apple"]),
                    decision=row["decision"],
                )
            )
            fh.write("\n")
            fh.write("  - Top Apple: " + ", ".join(f"[{i+1}]({url})" for i, url in enumerate(row["apple_urls"].split(", ")) if url) + "\n")
            fh.write("  - Recent eBay: " + ", ".join(f"[{i+1}]({url})" for i, url in enumerate(row["ebay_urls"].split(", ")) if url) + "\n")
    return report_files


__all__ = ["QueryAnalysis", "write_reports", "ReportFiles"]
