"""Resolve named or custom date ranges in the business timezone to UTC bounds."""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Literal, get_args
from zoneinfo import ZoneInfo

from app.core.exceptions import ValidationFailed

Period = Literal[
    "today", "yesterday", "this_week", "last_week", "this_month", "last_month",
    "this_quarter", "this_year", "last_7_days", "last_30_days", "all_time", "custom",
]
PERIODS = get_args(Period)


@dataclass(frozen=True)
class DateRange:
    start_date: date
    end_date: date       # inclusive
    start_utc: datetime
    end_utc: datetime    # exclusive

    def describe(self) -> dict:
        return {"start_date": self.start_date.isoformat(), "end_date": self.end_date.isoformat()}


def local_today(tz_name: str, now: datetime | None = None) -> date:
    return (now or datetime.now(timezone.utc)).astimezone(ZoneInfo(tz_name)).date()


def resolve_range(period: str | None, start_date: date | None, end_date: date | None,
                  tz_name: str, *, default: str = "last_7_days", now: datetime | None = None) -> DateRange:
    if start_date or end_date:
        if period not in (None, "custom"):
            raise ValidationFailed("Give either a period or start/end dates, not both")
        period = "custom"
    period = period or default
    today = local_today(tz_name, now)
    month_start = today.replace(day=1)
    week_start = today - timedelta(days=today.weekday())  # weeks start on Monday
    if period == "custom":
        if not (start_date and end_date):
            raise ValidationFailed("A custom range needs both start_date and end_date")
        start, end = start_date, end_date
    elif period == "today":
        start = end = today
    elif period == "yesterday":
        start = end = today - timedelta(days=1)
    elif period == "this_week":
        start, end = week_start, today
    elif period == "last_week":
        start, end = week_start - timedelta(days=7), week_start - timedelta(days=1)
    elif period == "this_month":
        start, end = month_start, today
    elif period == "last_month":
        end = month_start - timedelta(days=1)
        start = end.replace(day=1)
    elif period == "this_quarter":
        start, end = date(today.year, 3 * ((today.month - 1) // 3) + 1, 1), today
    elif period == "this_year":
        start, end = date(today.year, 1, 1), today
    elif period == "last_7_days":
        start, end = today - timedelta(days=6), today
    elif period == "last_30_days":
        start, end = today - timedelta(days=29), today
    elif period == "all_time":
        start, end = date(2000, 1, 1), today
    else:
        raise ValidationFailed(f"Unknown period: {period}")
    if end < start:
        raise ValidationFailed("end_date is before start_date")
    if start.year < 2000 or end.year > 2200:
        raise ValidationFailed("Dates are out of the supported range")
    tz = ZoneInfo(tz_name)
    to_utc = lambda d: datetime.combine(d, time.min, tz).astimezone(timezone.utc)
    return DateRange(start, end, to_utc(start), to_utc(end + timedelta(days=1)))
