# refurb-arb

`refurb-arb` estimates arbitrage spreads for refurbished Apple hardware by
comparing Apple Refurbished Store pricing with recent secondary market sales.
The project relies exclusively on publicly accessible pages and defaults to a
Playwright-powered scraper with a polite requests/BeautifulSoup fallback.

## Features

- Scrapes the Apple Refurbished US store for current pricing across Mac, iPad,
  iPhone, Watch, and other categories.
- Collects recent sold listings from eBay, opening detail pages to confirm the
  actual final price and sale date.
- Cleans listing titles/specifications to extract RAM and storage capacity
  values for fair comparisons.
- Applies robust statistics (IQR) to remove outliers before estimating market
  price quartiles.
- Computes estimated net proceeds after marketplace fees and shipping costs, and
  flags opportunities that exceed a target profit margin relative to Apple
  pricing.
- Persists results as both CSV and Markdown reports for easy review.
- Caches HTML responses to reduce load and supports on-disk persistence.
- Honors `robots.txt` by default with configurable overrides.

## Installation

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .[dev]
playwright install chromium
```

## Usage

### Single query

```bash
refurbarb --query "MacBook Pro 14-inch M1 Pro 16GB 1TB" --days 45
```

### Batch queries from YAML

```bash
refurbarb --from-file inputs/products.yaml --target-margin 120
```

### Requests fallback (no Playwright)

```bash
refurbarb --query "iPad Pro 12.9 256GB" --no-playwright
```

### Condition filter for eBay results

```bash
refurbarb --query "MacBook Air M2 16GB 512GB" --condition seller_refurb
```

### Ignore robots.txt (use with caution)

```bash
refurbarb --query "Mac mini M2 16GB" --ignore-robots
```

Reports are written to `outputs/results_<timestamp>.csv` and
`outputs/results_<timestamp>.md`.

## Spending Tracker (Local CSV + SQLite)

If you want to understand where your money is going, you can use the local
spending tracker. It imports CSV exports from budgeting tools (such as YNAB) or
bank statements and writes a summarized report plus category totals.

### Example CSV headers

The import expects columns similar to:

```
Date,Payee,Category,Memo,Outflow,Inflow
```

It can also handle a single `Amount` column (positive for inflow, negative for
spend).

### Import transactions

```bash
refurbarb-spend import --csv inputs/transactions.csv --db outputs/spend.db
```

### Generate a report

```bash
refurbarb-spend report --db outputs/spend.db --output-dir outputs
```

### One-shot import + report

```bash
refurbarb-spend run --csv inputs/transactions.csv --db outputs/spend.db
```

Reports are written to `outputs/spend_report_<timestamp>.md` and
`outputs/spend_category_totals_<timestamp>.csv`.

## Inputs

`inputs/products.yaml`

```yaml
- query: "MacBook Pro 14-inch M1 Pro 16GB 512GB"
  category: mac
- query: "iPad Pro 12.9 128GB"
  category: ipad
- query: "iPhone 13 Pro Max 256GB"
  category: iphone
```

## Testing

```bash
pytest
```

## Scraping Ethics

This project fetches only publicly accessible data and respects `robots.txt`
policies unless explicitly overridden via `--ignore-robots`. All requests are
rate-limited with exponential backoff and random jitter to minimize impact on
source sites. Scraping remains fragile: upstream markup changes or additional
bot protection may break extraction logic without warning. Use responsibly and
review terms of service for each source.
