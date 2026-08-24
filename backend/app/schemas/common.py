"""schema 共用工具：手動驗證並拋出與 zod 版本相同訊息的 AppError（≒ zod safeParse 慣例）。"""
import re
from datetime import datetime, timezone

from app.utils.app_error import AppError

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def validation_error(message: str) -> AppError:
    return AppError(400, message, "VALIDATION_ERROR")


def require_str(data: dict, field: str, message: str) -> str:
    value = data.get(field)
    if not isinstance(value, str) or value.strip() == "":
        raise validation_error(message)
    return value


def optional_trimmed_str(data: dict, field: str) -> str | None:
    value = data.get(field)
    if value is None:
        return None
    if not isinstance(value, str):
        raise validation_error(f"{field} 格式不正確")
    return value.strip()


def parse_date_str(data: dict, field: str, message: str = "日期格式須為 YYYY-MM-DD") -> str:
    value = data.get(field)
    if not isinstance(value, str) or not DATE_RE.match(value):
        raise validation_error(message)
    return value


def parse_optional_date_str(data: dict, field: str, message: str = "日期格式須為 YYYY-MM-DD") -> str | None:
    value = data.get(field)
    if value is None:
        return None
    if not isinstance(value, str) or not DATE_RE.match(value):
        raise validation_error(message)
    return value


def parse_datetime_field(data: dict, field: str, message: str = "時間格式不正確") -> datetime:
    value = data.get(field)
    if value is None:
        raise validation_error(message)
    return coerce_datetime(value, message)


def parse_optional_datetime_field(data: dict, field: str, message: str = "時間格式不正確") -> datetime | None:
    value = data.get(field)
    if value is None:
        return None
    return coerce_datetime(value, message)


def coerce_datetime(value, message: str = "時間格式不正確") -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if not isinstance(value, str):
        raise validation_error(message)
    normalized = value.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        raise validation_error(message) from None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def parse_positive_int(value, message: str) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        raise validation_error(message) from None
    if parsed <= 0:
        raise validation_error(message)
    return parsed


def parse_optional_positive_int(value, message: str) -> int | None:
    if value is None or value == "":
        return None
    return parse_positive_int(value, message)
