"""Local spending tracker backed by SQLite."""
from __future__ import annotations

import argparse
import csv
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Iterable, Optional


DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y")


@dataclass(slots=True)
class Transaction:
    txn_date: date
    payee: str
    memo: str
    category: str
    amount: float


def parse_date(value: str) -> date:
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Unsupported date format: {value!r}")


def parse_amount(row: dict[str, str]) -> float:
    def normalize_amount(raw: str) -> float:
        cleaned = raw.replace("$", "").replace(",", "").strip()
        return float(cleaned) if cleaned else 0.0

    outflow = row.get("Outflow") or row.get("outflow") or ""
    inflow = row.get("Inflow") or row.get("inflow") or ""
    amount = row.get("Amount") or row.get("amount") or ""
    if outflow:
        return -abs(normalize_amount(outflow))
    if inflow:
        return abs(normalize_amount(inflow))
    if amount:
        return normalize_amount(amount)
    return 0.0


def normalize_row(row: dict[str, str]) -> Transaction:
    return Transaction(
        txn_date=parse_date(row.get("Date") or row.get("date") or ""),
        payee=(row.get("Payee") or row.get("payee") or "Unknown").strip() or "Unknown",
        memo=(row.get("Memo") or row.get("memo") or "").strip(),
        category=(row.get("Category") or row.get("category") or "Uncategorized").strip()
        or "Uncategorized",
        amount=parse_amount(row),
    )


def connect_db(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            txn_date TEXT NOT NULL,
            payee TEXT NOT NULL,
            memo TEXT,
            category TEXT,
            amount REAL NOT NULL
        )
        """
    )
    return conn


def import_transactions(csv_path: Path, db_path: Path, reset: bool = False) -> int:
    conn = connect_db(db_path)
    if reset:
        conn.execute("DELETE FROM transactions")
    with csv_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        rows = [normalize_row(row) for row in reader if any(value.strip() for value in row.values())]
    conn.executemany(
        "INSERT INTO transactions (txn_date, payee, memo, category, amount) VALUES (?, ?, ?, ?, ?)",
        [(row.txn_date.isoformat(), row.payee, row.memo, row.category, row.amount) for row in rows],
    )
    conn.commit()
    conn.close()
    return len(rows)


def fetch_scalar(conn: sqlite3.Connection, query: str, params: Iterable | None = None) -> float:
    cursor = conn.execute(query, params or [])
    value = cursor.fetchone()[0]
    return float(value or 0.0)


def fetch_rows(conn: sqlite3.Connection, query: str, params: Iterable | None = None) -> list[tuple]:
    cursor = conn.execute(query, params or [])
    return cursor.fetchall()


def generate_report(
    db_path: Path,
    output_dir: Path,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> tuple[Path, Path]:
    conn = connect_db(db_path)
    where_clauses = []
    params: list[str] = []
    if start_date:
        where_clauses.append("txn_date >= ?")
        params.append(start_date.isoformat())
    if end_date:
        where_clauses.append("txn_date <= ?")
        params.append(end_date.isoformat())
    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    total_income = fetch_scalar(
        conn,
        f"SELECT SUM(amount) FROM transactions {where_sql} AND amount > 0"
        if where_sql
        else "SELECT SUM(amount) FROM transactions WHERE amount > 0",
        params,
    )
    total_spend = fetch_scalar(
        conn,
        f"SELECT SUM(amount) FROM transactions {where_sql} AND amount < 0"
        if where_sql
        else "SELECT SUM(amount) FROM transactions WHERE amount < 0",
        params,
    )
    net = total_income + total_spend

    category_rows = fetch_rows(
        conn,
        (
            "SELECT category, SUM(amount) AS total FROM transactions "
            f"{where_sql} GROUP BY category ORDER BY total ASC"
        ),
        params,
    )

    merchant_rows = fetch_rows(
        conn,
        (
            "SELECT payee, SUM(amount) AS total FROM transactions "
            f"{where_sql} GROUP BY payee ORDER BY total ASC LIMIT 10"
        ),
        params,
    )

    monthly_rows = fetch_rows(
        conn,
        (
            "SELECT substr(txn_date, 1, 7) AS month, SUM(amount) AS total "
            "FROM transactions "
            f"{where_sql} GROUP BY month ORDER BY month"
        ),
        params,
    )

    recurring_rows = fetch_rows(
        conn,
        (
            "SELECT payee, category, ROUND(AVG(amount), 2) AS avg_amount, "
            "COUNT(DISTINCT substr(txn_date, 1, 7)) AS months "
            "FROM transactions "
            f"{where_sql} GROUP BY payee, category "
            "HAVING months >= 3 ORDER BY months DESC, avg_amount ASC"
        ),
        params,
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = output_dir / f"spend_report_{timestamp}.md"
    category_csv = output_dir / f"spend_category_totals_{timestamp}.csv"

    with category_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["Category", "Total"])
        for category, total in category_rows:
            writer.writerow([category, f"{total:.2f}"])

    def fmt(amount: float) -> str:
        return f"${amount:,.2f}"

    with report_path.open("w", encoding="utf-8") as handle:
        handle.write("# Spending Summary\n\n")
        if start_date or end_date:
            handle.write("**Date Range:** ")
            handle.write(start_date.isoformat() if start_date else "Beginning")
            handle.write(" → ")
            handle.write(end_date.isoformat() if end_date else "Today")
            handle.write("\n\n")
        handle.write(f"- **Total income:** {fmt(total_income)}\n")
        handle.write(f"- **Total spend:** {fmt(total_spend)}\n")
        handle.write(f"- **Net:** {fmt(net)}\n\n")

        handle.write("## Spend by Category\n\n")
        for category, total in category_rows:
            handle.write(f"- {category}: {fmt(total)}\n")

        handle.write("\n## Top Merchants (by spend)\n\n")
        for payee, total in merchant_rows:
            handle.write(f"- {payee}: {fmt(total)}\n")

        handle.write("\n## Monthly Totals\n\n")
        for month, total in monthly_rows:
            handle.write(f"- {month}: {fmt(total)}\n")

        handle.write("\n## Recurring Transactions (3+ months)\n\n")
        if not recurring_rows:
            handle.write("No recurring transactions detected yet.\n")
        else:
            for payee, category, avg_amount, months in recurring_rows:
                handle.write(
                    f"- {payee} ({category}) avg {fmt(avg_amount)} over {months} months\n"
                )

    conn.close()
    return report_path, category_csv


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Track spending locally with CSV imports and a SQLite-backed report.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    import_parser = subparsers.add_parser("import", help="Import transactions from a CSV file")
    import_parser.add_argument("--csv", required=True, type=Path, help="CSV export to import")
    import_parser.add_argument(
        "--db", default=Path("outputs/spend.db"), type=Path, help="SQLite database path")
    import_parser.add_argument(
        "--reset", action="store_true", help="Delete existing transactions before import")

    report_parser = subparsers.add_parser("report", help="Generate a spending report")
    report_parser.add_argument(
        "--db", default=Path("outputs/spend.db"), type=Path, help="SQLite database path")
    report_parser.add_argument(
        "--output-dir", default=Path("outputs"), type=Path, help="Directory for report files")
    report_parser.add_argument("--start", type=parse_date, help="Start date (YYYY-MM-DD)")
    report_parser.add_argument("--end", type=parse_date, help="End date (YYYY-MM-DD)")

    run_parser = subparsers.add_parser("run", help="Import CSV and generate a report")
    run_parser.add_argument("--csv", required=True, type=Path, help="CSV export to import")
    run_parser.add_argument(
        "--db", default=Path("outputs/spend.db"), type=Path, help="SQLite database path")
    run_parser.add_argument(
        "--output-dir", default=Path("outputs"), type=Path, help="Directory for report files")
    run_parser.add_argument("--start", type=parse_date, help="Start date (YYYY-MM-DD)")
    run_parser.add_argument("--end", type=parse_date, help="End date (YYYY-MM-DD)")
    run_parser.add_argument(
        "--reset", action="store_true", help="Delete existing transactions before import")

    return parser


def main(argv: Optional[list[str]] = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "import":
        count = import_transactions(args.csv, args.db, reset=args.reset)
        print(f"Imported {count} transactions into {args.db}.")
        return
    if args.command == "report":
        report_path, category_csv = generate_report(args.db, args.output_dir, args.start, args.end)
        print(f"Report written to {report_path} and {category_csv}.")
        return
    if args.command == "run":
        count = import_transactions(args.csv, args.db, reset=args.reset)
        report_path, category_csv = generate_report(args.db, args.output_dir, args.start, args.end)
        print(f"Imported {count} transactions into {args.db}.")
        print(f"Report written to {report_path} and {category_csv}.")
        return


__all__ = ["import_transactions", "generate_report", "main"]
