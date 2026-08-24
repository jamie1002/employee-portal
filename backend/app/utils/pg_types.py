"""asyncpg 要求 DATE/TIME 欄位的參數為原生 Python date/time 物件，不接受字串。
本模組集中做「YYYY-MM-DD」／「HH:mm[:ss]」字串到原生型別的轉換，供各 repository 呼叫。
"""
from datetime import date, time


def pg_date(value: str | None) -> date | None:
    if value is None:
        return None
    return date.fromisoformat(value)


def pg_time(value: str | None) -> time | None:
    if value is None:
        return None
    return time.fromisoformat(value)
