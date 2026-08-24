"""批次三 #21：匯出模組。畫面預覽與 .xlsx 下載共用同一份資料組裝邏輯，
只有最後「轉成 JSON」或「轉成 xlsx bytes」不同（見決策 B：只出 xlsx 不出 PDF，
理由是 CJK 字型在 PDF 產生器裡沒有內建支援，openpyxl 完全不受此限）。
"""
import io

from openpyxl import Workbook

from app.config.settings import settings
from app.repositories import attendance as attendance_repository
from app.repositories import room_booking as room_booking_repository
from app.repositories import user as user_repository
from app.schemas.export import EXPORT_COLUMNS
from app.utils.datetime_utils import to_taipei


def _scope_filters(kind: str, filters: dict, requester: dict) -> dict:
    """manager 的部門範圍在這裡強制注入、覆蓋任何前端傳來的 department_id
    ——不信任前端傳來的 filter（批次三 #21 明確要求）。"""
    scoped = dict(filters)
    if requester["role"] == "manager":
        scoped["department_id"] = requester["department_id"]
    return scoped


async def _fetch_rows(kind: str, filters: dict) -> list[dict]:
    if kind == "employees":
        return await user_repository.find_all(department_id=filters.get("department_id"))
    if kind == "attendance":
        return await attendance_repository.find_all(
            user_id=filters.get("user_id"),
            department_id=filters.get("department_id"),
            start_date=filters.get("start_date"),
            end_date=filters.get("end_date"),
        )
    return await room_booking_repository.find_all_in_range(
        start_date=filters.get("start_date"),
        end_date=filters.get("end_date"),
        room_id=filters.get("room_id"),
        department_id=filters.get("department_id"),
    )


def _project(rows: list[dict], columns: list[str]) -> list[list]:
    """畫面預覽與 xlsx 下載共用同一份投影結果，故時間欄位在這裡就轉成台北當地時間
    的可讀字串——若只在 build_export_xlsx() 轉，JSON 預覽會秀出 UTC ISO 字串，
    跟下載下來的 xlsx 顯示不一致。"""
    return [[_to_cell_value(row.get(col)) for col in columns] for row in rows]


async def get_export_preview(kind: str, columns: list[str], filters: dict, requester: dict) -> dict:
    """requester 的角色白名單（僅 admin／manager）由路由層的 require_roles() 卡，
    這裡只需要處理 manager 的部門範圍強制注入。"""
    scoped_filters = _scope_filters(kind, filters, requester)
    rows = await _fetch_rows(kind, scoped_filters)
    labels = EXPORT_COLUMNS[kind]

    return {
        "columns": [{"key": c, "label": labels[c]} for c in columns],
        "rows": _project(rows, columns),
        "total": len(rows),
    }


async def build_export_xlsx(kind: str, columns: list[str], filters: dict, requester: dict) -> bytes:
    preview = await get_export_preview(kind, columns, filters, requester)

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = kind[:31]  # Excel 工作表名稱上限 31 字元。
    sheet.append([c["label"] for c in preview["columns"]])
    for row in preview["rows"]:
        sheet.append(row)

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _to_cell_value(value):
    """時間欄位一律轉成台北當地時間的可讀字串——資料庫存的是 UTC TIMESTAMPTZ，
    報表閱讀者是台灣的 HR／主管，直接秀 UTC 字串反而要自己心算時差。"""
    if value is None:
        return None
    if hasattr(value, "isoformat") and hasattr(value, "tzinfo"):
        parts = to_taipei(value, settings.APP_TIMEZONE)
        return f"{parts.year:04d}-{parts.month:02d}-{parts.day:02d} {parts.hour:02d}:{parts.minute:02d}:{parts.second:02d}"
    return value
