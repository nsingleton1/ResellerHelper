from datetime import datetime, timedelta

import pytest

from refurbarb.parse_utils import (
    parse_capacity,
    parse_price,
    parse_sold_date,
    remove_outliers,
    summarize_prices,
    top_n,
    within_days,
)


def test_parse_price_variants():
    assert parse_price("US $1,299.00") == 1299.00
    assert parse_price("$899") == 899.0
    assert parse_price("Price: $1,199.99") == 1199.99
    with pytest.raises(ValueError):
        parse_price("not a price")


def test_parse_capacity():
    ram, storage = parse_capacity("M1 Pro 16GB RAM 1TB SSD")
    assert ram == 16
    assert storage == 1024
    ram, storage = parse_capacity("8GB 256GB")
    assert ram == 8
    assert storage == 256


def test_parse_sold_date():
    dt = parse_sold_date("Sold Oct 5, 2025")
    assert dt.year == 2025 and dt.month == 10 and dt.day == 5
    dt2 = parse_sold_date("Ended: Sep 1, 2023")
    assert dt2.year == 2023 and dt2.month == 9 and dt2.day == 1
    with pytest.raises(ValueError):
        parse_sold_date("Listed on Jan 1, 2020")


def test_remove_outliers_and_summary():
    values = [100, 105, 110, 5000]
    cleaned = remove_outliers(values)
    assert 5000 not in cleaned
    count, p25, p50, p75 = summarize_prices(cleaned)
    assert count == len(cleaned)
    assert p25 <= p50 <= p75


def test_within_days():
    assert within_days(datetime.utcnow() - timedelta(days=5), 7)
    assert not within_days(datetime.utcnow() - timedelta(days=40), 30)


def test_top_n_generic():
    assert top_n([1, 2, 3, 4], 2) == [1, 2]
