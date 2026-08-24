"""≒ Node 版 datetime.test.js。"""
from datetime import datetime, timezone

from app.utils.datetime_utils import format_time, get_business_date


def test_utc_2330_maps_to_next_day_taipei():
    utc_time = datetime(2026, 3, 4, 23, 30, tzinfo=timezone.utc)
    assert get_business_date(utc_time) == "2026-03-05"


def test_utc_1530_maps_to_same_day_taipei():
    utc_time = datetime(2026, 3, 4, 15, 30, tzinfo=timezone.utc)
    assert get_business_date(utc_time) == "2026-03-04"


def test_default_timezone_is_taipei():
    utc_time = datetime(2026, 1, 1, 16, 0, tzinfo=timezone.utc)
    assert get_business_date(utc_time) == "2026-01-02"


def test_format_time_returns_taipei_hms():
    utc_time = datetime(2026, 3, 4, 1, 5, 9, tzinfo=timezone.utc)
    assert format_time(utc_time) == "09:05:09"
