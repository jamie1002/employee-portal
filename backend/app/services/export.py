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
from app.utils.app_error import AppError
from app.utils.datetime_utils import to_taipei


async def _scope_filters(kind: str, filters: dict, requester: dict) -> dict:
    """manager 的部門範圍在這裡強制注入、覆蓋任何前端傳來的 department_id
    ——不信任前端傳來的 filter（批次三 #21 明確要求）。

    v1.4 需求二.1：manager 的範圍限制依 kind 分流——
    - employees／attendance：manager 僅能匯出所屬部門，強制注入 department_id。
      manager 尚未被指派部門（department_id IS NULL）時直接拒絕（403），而不是
      誤將 None 當成「不限部門」放行成全公司範圍——這是 v1.3 遺留的既有漏洞，
      這裡一併修正。attendance 額外允許指定 user_id 篩選特定員工，但必須驗證
      該員工屬於 manager 自己的部門（比照 attendance_changes.py 的既有寫法）。
    - room-bookings：manager 不受部門限制，可匯出全公司資料（需求二.1 明確要求，
      場地借用本就是公司資源，不像出勤／員工資訊涉及部門隱私範圍）。
    """
    scoped = dict(filters)
    if requester["role"] != "manager" or kind == "room-bookings":
        return scoped

    if requester["department_id"] is None:
        raise AppError(403, "尚未指派所屬部門，無法匯出資料", "FORBIDDEN")
    scoped["department_id"] = requester["department_id"]

    if kind == "attendance" and scoped.get("user_id") is not None:
        target = await user_repository.find_public_by_id(scoped["user_id"])
        if not target or target["department_id"] != requester["department_id"]:
            raise AppError(403, "僅能匯出所屬部門成員的出勤資料", "FORBIDDEN")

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


# v1.4 需求一.3：出勤匯出預設取「修正後紀錄」（補打卡核准 UPSERT 覆蓋後的值）；
# 勾選「匯出原始出勤資料」時，這兩個欄位改讀 original_punch_in_time／
# original_punch_out_time（見 upsert_attendance() 對這兩欄的寫入規則），表頭同步標註
# 「（原始）」避免與修正後的版本混淆。status／work_hours 沒有原始版本可還原
# （系統從未落地保存補打卡覆蓋前的狀態與工時），一律維持修正後結果。
_RAW_ATTENDANCE_FIELD_MAP = {"punch_in_time": "original_punch_in_time", "punch_out_time": "original_punch_out_time"}
_RAW_ATTENDANCE_LABEL_OVERRIDE = {"punch_in_time": "上班時間（原始）", "punch_out_time": "下班時間（原始）"}


def _project(rows: list[dict], columns: list[str], raw: bool = False) -> list[list]:
    """畫面預覽與 xlsx 下載共用同一份投影結果，故時間欄位在這裡就轉成台北當地時間
    的可讀字串——若只在 build_export_xlsx() 轉，JSON 預覽會秀出 UTC ISO 字串，
    跟下載下來的 xlsx 顯示不一致。"""
    def _row_value(row: dict, col: str):
        source_col = _RAW_ATTENDANCE_FIELD_MAP.get(col, col) if raw else col
        return _to_cell_value(row.get(source_col))

    return [[_row_value(row, col) for col in columns] for row in rows]


async def get_export_preview(kind: str, columns: list[str], filters: dict, requester: dict) -> dict:
    """requester 的角色白名單（僅 admin／manager）由路由層的 require_roles() 卡，
    這裡只需要處理 manager 的部門範圍強制注入。"""
    scoped_filters = await _scope_filters(kind, filters, requester)
    rows = await _fetch_rows(kind, scoped_filters)
    labels = EXPORT_COLUMNS[kind]
    raw = kind == "attendance" and bool(filters.get("raw"))

    def _label(col: str) -> str:
        if raw and col in _RAW_ATTENDANCE_LABEL_OVERRIDE:
            return _RAW_ATTENDANCE_LABEL_OVERRIDE[col]
        return labels[col]

    return {
        "columns": [{"key": c, "label": _label(c)} for c in columns],
        "rows": _project(rows, columns, raw=raw),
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
