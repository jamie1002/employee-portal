"""v1.6 批 C3：展示種子資料（seed ＋ backfill）整體業務規則驗證，全表掃描而非抽查
特定日期。

根因：v1.4／v1.5 都曾發生「種子資料寫死的示範數字違反系統自己剛加上的規則」
（v1.4 的請假審核時序矛盾、v1.5 的加班申請起算時間早於自己算出的最早可申請時間），
兩次都是手改數字、事後才由使用者實測發現，沒有任何測試在驗證種子資料本身是否
通過系統的業務規則。本檔補上這道防線：每一筆種子與回填資料都必須用正式的純函式
重新驗算一次，而不是抽查特定劇本的語意（那是 test_seed_data_consistency.py 在做的事）。
"""
from app.repositories import settings as settings_repository
from app.services import attendance_effective
from app.services.attendance import (
    _leave_context,
    calculate_work_hours,
    compute_overtime_eligible_start,
    judge_status,
)
from app.services.leave_hours import calculate_leave_hours, calculate_overtime_hours
from app.services.workday import is_workday
from app.utils.datetime_utils import to_taipei

TZ = "Asia/Taipei"


def _punch_date_of(moment) -> str:
    parts = to_taipei(moment, TZ)
    return f"{parts.year}-{parts.month:02d}-{parts.day:02d}"


class _WorkdayCache:
    """同一天在種子資料中會被多位使用者共用，快取避免每一列都重新查一次假日表。"""

    def __init__(self):
        self._cache: dict[str, bool] = {}

    async def get(self, date_str: str) -> bool:
        if date_str not in self._cache:
            self._cache[date_str] = await is_workday(date_str)
        return self._cache[date_str]


async def test_all_attendance_rows_match_recomputed_status_and_hours(db):
    """每一筆有實際打卡的 attendances 原始列，其 status／work_hours 都必須等於
    以該列打卡時間、當下的 system_settings 與當日已核准請假重新算出的結果——
    抓的是「佔位符與正式規則漂移」：seed／backfill 若手算或用舊規則算出的示範
    數字，跟現在的 judge_status()／calculate_work_hours() 對不上就會在這裡爆掉。
    """
    work_settings = await settings_repository.get_settings()
    workday_cache = _WorkdayCache()

    rows = await db.fetch(
        """SELECT user_id, to_char(punch_date, 'YYYY-MM-DD') AS punch_date,
                  punch_in_time, punch_out_time, status, work_hours
           FROM attendances WHERE punch_in_time IS NOT NULL"""
    )
    assert len(rows) > 0

    for row in rows:
        punch_date = row["punch_date"]
        workday = await workday_cache.get(punch_date)
        expected_start, leave_hours = await _leave_context(row["user_id"], punch_date, work_settings, TZ, workday)

        expected_status = (
            "holiday_work" if not workday else judge_status(row["punch_in_time"], work_settings, TZ, expected_start)
        )
        assert row["status"] == expected_status, (row["user_id"], punch_date, row["status"], expected_status)

        if row["punch_out_time"] is not None:
            expected_hours = calculate_work_hours(
                row["punch_in_time"], row["punch_out_time"], punch_date, work_settings, TZ, workday,
                expected_start=expected_start, leave_hours=leave_hours,
            )
            actual_hours = float(row["work_hours"]) if row["work_hours"] is not None else None
            assert actual_hours == expected_hours, (row["user_id"], punch_date, actual_hours, expected_hours)


async def test_all_leave_requests_hours_match_recomputed_value(db):
    """每一筆請假申請的 hours 都必須等於 calculate_leave_hours() 依目前 system_settings
    重新算出的值——確保 seed 沒有手算出跟正式規則（含 v1.6 的緩衝窗）不同步的時數。
    """
    work_settings = await settings_repository.get_settings()
    rows = await db.fetch("SELECT user_id, start_time, end_time, hours FROM leave_requests")
    assert len(rows) > 0

    for row in rows:
        expected_hours = calculate_leave_hours(row["start_time"], row["end_time"], work_settings, TZ)
        assert float(row["hours"]) == expected_hours, (row["user_id"], row["start_time"], row["hours"], expected_hours)


async def test_all_overtime_requests_hours_match_recomputed_value(db):
    work_settings = await settings_repository.get_settings()
    rows = await db.fetch("SELECT user_id, start_time, end_time, hours FROM overtime_requests")
    assert len(rows) > 0

    for row in rows:
        expected_hours = calculate_overtime_hours(row["start_time"], row["end_time"], work_settings, TZ)
        assert float(row["hours"]) == expected_hours, (row["user_id"], row["start_time"], row["hours"], expected_hours)


async def test_all_overtime_requests_start_at_or_after_eligible_start(db):
    """每一筆加班申請的開始時間都不得早於當天生效出勤算出的最早可申請時間——
    這正是 v1.5 種子資料自己違反的規則（8/21 加班從 18:30 開始申請，但當天出勤
    09:05–18:10 算出的最早可申請時間是 18:35）。完全沒有出勤紀錄的日子不擋
    （對應 overtime_request.py::create() 的既有豁免邏輯，見 compute_overtime_eligible_start
    僅在 resolved 且有 effective_punch_in_time 時才檢查）。
    """
    work_settings = await settings_repository.get_settings()
    workday_cache = _WorkdayCache()

    rows = await db.fetch("SELECT user_id, start_time, end_time FROM overtime_requests")
    assert len(rows) > 0

    for row in rows:
        punch_date = _punch_date_of(row["start_time"])
        resolved = await attendance_effective.resolve_one(row["user_id"], punch_date)
        if not resolved or not resolved.get("effective_punch_in_time"):
            continue

        workday = await workday_cache.get(punch_date)
        expected_start, leave_hours = await _leave_context(row["user_id"], punch_date, work_settings, TZ, workday)

        eligible_start = compute_overtime_eligible_start(
            resolved["effective_punch_in_time"], punch_date, work_settings, TZ, workday,
            expected_start=expected_start, leave_hours=leave_hours,
        )
        assert row["start_time"] >= eligible_start, (row["user_id"], punch_date, row["start_time"], eligible_start)


async def test_all_reviewed_requests_have_reviewer_and_created_before_reviewed(db):
    """已核准／已駁回的三種申請單都必須有 reviewer_id，且 created_at 早於
    reviewed_at（v1.4／v1.5 都曾因漏指定 created_at 出現時序倒置的矛盾）。
    集中在本檔管理，取代原本散落在個別劇本測試裡的零星斷言。
    """
    for table in ("punch_requests", "leave_requests", "overtime_requests"):
        rows = await db.fetch(
            f"SELECT status, reviewer_id, reviewed_at, created_at FROM {table} WHERE status IN ('approved', 'rejected')"
        )
        assert len(rows) > 0, table
        for row in rows:
            assert row["reviewer_id"] is not None, (table, row["status"])
            assert row["reviewed_at"] is not None, (table, row["status"])
            assert row["created_at"] < row["reviewed_at"], (table, row["created_at"], row["reviewed_at"])


async def test_pending_requests_have_no_reviewer(db):
    """待審核的申請單不該有審核者／審核時間（避免 seed 手滑填了審核欄位卻留著 pending 狀態）。"""
    for table in ("punch_requests", "leave_requests", "overtime_requests"):
        rows = await db.fetch(f"SELECT reviewer_id, reviewed_at FROM {table} WHERE status = 'pending'")
        for row in rows:
            assert row["reviewer_id"] is None, table
            assert row["reviewed_at"] is None, table
