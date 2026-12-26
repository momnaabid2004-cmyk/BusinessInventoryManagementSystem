from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from app.core.exceptions import ValidationFailed
from app.utils.money import allocate, div_half_up, fmt, to_minor
from app.utils.periods import resolve_range


def test_money_is_exact():
    assert to_minor("0.10") + to_minor("0.20") == to_minor("0.30")
    assert to_minor(Decimal("10.5")) == 1050
    assert fmt(-305) == "-3.05"
    assert div_half_up(5, 2) == 3


@pytest.mark.parametrize("bad", ["-1", "1.005", "abc", "NaN", "Infinity"])
def test_invalid_money(bad):
    with pytest.raises(ValidationFailed):
        to_minor(bad)


@pytest.mark.parametrize("total,weights", [(100, [1, 1, 1]), (1, [500, 500]), (0, [3, 4]), (7, [0, 0, 5])])
def test_allocation_always_adds_up(total, weights):
    assert sum(allocate(total, weights)) == total


# 2026-12-22 20:30 UTC is already 01:30 on Wednesday 23rd in Karachi.
NOW = datetime(2026, 12, 22, 20, 30, tzinfo=timezone.utc)


@pytest.mark.parametrize("period,start,end", [
    ("today", "2026-12-23", "2026-12-23"), ("yesterday", "2026-12-22", "2026-12-22"),
    ("this_week", "2026-12-21", "2026-12-23"), ("last_week", "2026-12-14", "2026-12-20"),
    ("this_month", "2026-12-01", "2026-12-23"), ("last_month", "2026-11-01", "2026-11-30"),
    ("this_quarter", "2026-10-01", "2026-12-23"), ("last_7_days", "2026-12-17", "2026-12-23"),
])
def test_relative_periods_use_business_timezone(period, start, end):
    r = resolve_range(period, None, None, "Asia/Karachi", now=NOW)
    assert (r.start_date.isoformat(), r.end_date.isoformat()) == (start, end)


def test_day_boundaries_are_converted_to_utc():
    r = resolve_range("today", None, None, "Asia/Karachi", now=NOW)
    assert r.start_utc.isoformat() == "2026-12-22T19:00:00+00:00"
    assert r.end_utc.isoformat() == "2026-12-23T19:00:00+00:00"


@pytest.mark.parametrize("args", [("custom", date(2026, 1, 2), None), (None, date(2026, 2, 1), date(2026, 1, 1)),
                                  ("today", date(2026, 1, 1), date(2026, 1, 2))])
def test_bad_ranges(args):
    with pytest.raises(ValidationFailed):
        resolve_range(*args, "UTC")
