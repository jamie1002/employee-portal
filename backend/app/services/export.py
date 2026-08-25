"""批次三 #21 / v1.5 批 E：匯出模組。畫面預覽與 .xlsx 下載共用同一份資料組裝邏輯，
只有最後「轉成 JSON」或「轉成 xlsx bytes」不同（見決策 B：只出 xlsx 不出 PDF，
理由是 CJK 字型在 PDF 產生器裡沒有內建支援，openpyxl 完全不受此限）。
"""
import io

from openpyxl import Workbook

from app.config.settings import settings
from app.repositories import attendance as attendance_repository
from app.repositories import room_booking as room_booking_repository
from app.repositories import user as user_repository
from app.schemas.export import ATTENDANCE_LIKE_KINDS, EXPORT_COLUMNS
from app.services import attendance_effective
from app.utils.app_error import AppError
from app.utils.clock import get_virtual_now
from app.utils.datetime_utils import get_business_date, to_taipei

# 匯出未指定日期篩選時的預設查詢範圍——v1.5 起出勤匯出走 attendance_effective
# 的生效值解析，需要明確的起訖日期（不像舊版 find_all() 日期參數是選填、省略
# 即代表不限制）。範圍夠寬以涵蓋任何實際資料，起始日期沒有下限疑慮
# （查詢只回傳有資料的列，不會因為範圍寬而變慢）。
_EXPORT_EARLIEST_DATE = "2000-01-01"

_PUNCH_TYPE_LABEL = {"in": "補上班卡", "out": "補下班卡", "both": "補上下班卡"}
_REQUEST_STATUS_LABEL = {"pending": "待審核", "approved": "已核准", "rejected": "已駁回"}


async def _scope_filters(kind: str, filters: dict, requester: dict) -> dict:
    """manager 的部門範圍在這裡強制注入、覆蓋任何前端傳來的 department_id
    ——不信任前端傳來的 filter（批次三 #21 明確要求）。

    v1.4 需求二.1 / v1.5 批 E：manager 的範圍限制依 kind 分流——
    - employees／attendance／attendance-raw／attendance-changes：manager 僅能
      匯出所屬部門，強制注入 department_id。manager 尚未被指派部門
      （department_id IS NULL）時直接拒絕（403），而不是誤將 None 當成
      「不限部門」放行成全公司範圍——這是 v1.3 遺留的既有漏洞，這裡一併修正。
      三種出勤相關類型都額外允許指定 user_id 篩選特定員工，但必須驗證該員工
      屬於 manager 自己的部門（比照 attendance_changes.py 的既有寫法）。
    - room-bookings：manager 不受部門限制，可匯出全公司資料（需求二.1 明確要求，
      場地借用本就是公司資源，不像出勤／員工資訊涉及部門隱私範圍）。
    """
    scoped = dict(filters)
    if requester["role"] != "manager" or kind == "room-bookings":
        return scoped

    if requester["department_id"] is None:
        raise AppError(403, "尚未指派所屬部門，無法匯出資料", "FORBIDDEN")
    scoped["department_id"] = requester["department_id"]

    if kind in ATTENDANCE_LIKE_KINDS and scoped.get("user_id") is not None:
        target = await user_repository.find_public_by_id(scoped["user_id"])
        if not target or target["department_id"] != requester["department_id"]:
            raise AppError(403, "僅能匯出所屬部門成員的出勤資料", "FORBIDDEN")

    return scoped


async def _resolve_attendance_user_ids(filters: dict) -> list[int]:
    if filters.get("user_id") is not None:
        return [filters["user_id"]]
    members = await user_repository.find_all(department_id=filters.get("department_id"))
    return [m["id"] for m in members]


def _attendance_date_range(filters: dict, today: str) -> tuple[str, str]:
    start_date = filters.get("start_date") or _EXPORT_EARLIEST_DATE
    end_date = filters.get("end_date") or today
    return start_date, end_date


def _project_change_row(row: dict) -> dict:
    """把 find_changes() 的原始欄位組成 EXPORT_COLUMNS["attendance-changes"]
    需要的扁平欄位——「申請類型」「目標日期／時段」「申請內容」都是組合欄位，
    SQL 端不易表達清楚，這裡用純函式組裝。"""
    status_label = _REQUEST_STATUS_LABEL.get(row["status"], row["status"])

    if row["source"] == "punch_request":
        request_type = "補打卡申請"
        period = row["start_date"]
        type_label = _PUNCH_TYPE_LABEL.get(row.get("punch_type"), row.get("punch_type"))
        parts = [type_label]
        if row.get("requested_in_time"):
            parts.append(f"上班：{_to_cell_value(row['requested_in_time'])}")
        if row.get("requested_out_time"):
            parts.append(f"下班：{_to_cell_value(row['requested_out_time'])}")
        detail = "　".join(parts)
    else:
        request_type = "請假申請"
        period = f"{_to_cell_value(row['leave_start_time'])} ~ {_to_cell_value(row['leave_end_time'])}"
        detail = f"{row.get('leave_type')}（共 {row.get('hours')} 小時）　{row.get('reason') or ''}"

    return {
        **row,
        "request_type": request_type,
        "period": period,
        "detail": detail,
        "status": status_label,
    }


async def _fetch_rows(kind: str, filters: dict) -> list[dict]:
    if kind == "employees":
        return await user_repository.find_all(department_id=filters.get("department_id"))

    if kind in ATTENDANCE_LIKE_KINDS:
        today = get_business_date(await get_virtual_now(), tz=settings.APP_TIMEZONE)
        start_date, end_date = _attendance_date_range(filters, today)
        user_ids = await _resolve_attendance_user_ids(filters)

        if kind == "attendance":
            # v1.5：生效出勤（見 attendance_effective.py）——EXPORT_COLUMNS 的欄位鍵
            # 直接對應 resolve_range() 回傳的 effective_* 欄位，不需要額外投影。
            return await attendance_effective.resolve_range(user_ids, start_date, end_date)
        if kind == "attendance-raw":
            return await attendance_effective.resolve_raw_range(user_ids, start_date, end_date)
        # attendance-changes
        rows = await attendance_repository.find_changes(user_ids, start_date, end_date)
        return [_project_change_row(r) for r in rows]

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
    scoped_filters = await _scope_filters(kind, filters, requester)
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
    報表閱讀者是台灣的 HR／主管，直接秀 UTC 字串反而要自己心算時差。
    布林欄位（早退／是否異動）轉成中文「是」／「否」，比 TRUE／FALSE 更易讀。
    """
    if value is None:
        return None
    if isinstance(value, bool):
        return "是" if value else "否"
    if hasattr(value, "isoformat") and hasattr(value, "tzinfo"):
        parts = to_taipei(value, settings.APP_TIMEZONE)
        return f"{parts.year:04d}-{parts.month:02d}-{parts.day:02d} {parts.hour:02d}:{parts.minute:02d}:{parts.second:02d}"
    return value
