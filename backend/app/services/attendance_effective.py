"""v1.5：出勤資料改為純衍生——`attendances` 只保存原始打卡事實，異動後的「生效值」
（補打卡核准覆蓋後的時間、請假核准後的狀態與工時）在讀取時 join 已核准申請單即時
算出，不落地寫回 `attendances`（見 README「出勤資料純衍生」技術決策）。

所有出勤讀取路徑（個人紀錄、全公司紀錄、今日狀態、匯出）都必須經過這裡，
不得各自重算一套生效值邏輯。
"""
import asyncio
from collections import defaultdict
from datetime import date, timedelta

from app.config.settings import settings as app_settings
from app.repositories import attendance as attendance_repository
from app.repositories import holiday as holiday_repository
from app.repositories import leave_request as leave_request_repository
from app.repositories import punch_request as punch_request_repository
from app.repositories import settings as settings_repository
from app.repositories import user as user_repository
from app.services.attendance import (
    calculate_work_hours,
    compute_expected_start,
    compute_leave_hours_for_date,
    compute_normal_work_end,
    daily_work_hours,
    judge_early_leave,
    judge_status,
)
from app.services.leave_hours import calculate_leave_hours_by_day
from app.utils.clock import get_virtual_now
from app.utils.datetime_utils import get_business_date, is_weekend, to_taipei


def _dates_between(start_date: str, end_date: str) -> list[str]:
    y1, m1, d1 = (int(p) for p in start_date.split("-"))
    y2, m2, d2 = (int(p) for p in end_date.split("-"))
    cursor = date(y1, m1, d1)
    last = date(y2, m2, d2)
    out = []
    while cursor <= last:
        out.append(cursor.isoformat())
        cursor += timedelta(days=1)
    return out


def resolve_row(
    *,
    punch_date: str,
    raw_row: dict | None,
    approved_punch_request: dict | None,
    leave_intervals: list[tuple],
    full_day_leave_hours: float | None,
    work_settings: dict,
    tz: str,
    workday: bool,
    today: str,
    user: dict | None = None,
    has_changes: bool = False,
) -> dict:
    """純函式：把一天的「原始出勤列（可能不存在）＋ 該日已核准補打卡／請假資訊」
    解析成生效值。呼叫端須先確定 workday／today／leave_intervals 等上下文。

    `has_changes`（v1.6 新增）：當天是否存在任何狀態（不論待審、已核准、已駁回）
    的補打卡或請假申請——與 `is_adjusted` 語意不同：`is_adjusted` 只在已核准且
    真的改動生效值時才為真；`has_changes` 純粹標記「這天有異動申請、畫面上該
    在日期旁提示一下」，即使申請被駁回、或還在待審核也一樣（實測回報：請假被
    駁回或補打卡待審核的日子，目前完全看不出來這天有異動過）。
    """
    effective_in = (approved_punch_request or {}).get("requested_in_time") or (raw_row or {}).get("punch_in_time")
    effective_out = (approved_punch_request or {}).get("requested_out_time") or (raw_row or {}).get("punch_out_time")

    is_full_day_leave = full_day_leave_hours is not None
    is_adjusted = bool(
        approved_punch_request
        and (approved_punch_request.get("requested_in_time") or approved_punch_request.get("requested_out_time"))
    ) or is_full_day_leave

    if not workday:
        effective_status = "holiday_work" if effective_in else (raw_row or {}).get("status")
        effective_work_hours = None
        effective_is_early_leave = False
    elif is_full_day_leave:
        effective_status = "on_leave"
        effective_work_hours = round(full_day_leave_hours * 100) / 100
        effective_is_early_leave = False
    elif effective_in:
        expected_start = compute_expected_start(punch_date, work_settings, tz, leave_intervals)
        leave_hours = compute_leave_hours_for_date(punch_date, leave_intervals, work_settings, tz)
        effective_status = judge_status(effective_in, work_settings, tz, expected_start)
        effective_work_hours = calculate_work_hours(
            effective_in, effective_out, punch_date, work_settings, tz, workday,
            expected_start=expected_start, leave_hours=leave_hours,
        )
        effective_is_early_leave = False
        if effective_out:
            normal_end = compute_normal_work_end(
                effective_in, punch_date, work_settings, tz, expected_start, leave_hours
            )
            effective_is_early_leave = judge_early_leave(effective_out, normal_end, workday)
    else:
        effective_status = "absent"
        effective_work_hours = None
        effective_is_early_leave = False

    is_missing_punch_out = bool(workday and effective_in and not effective_out and punch_date < today)

    base = dict(raw_row) if raw_row else {"punch_in_time": None, "punch_out_time": None, "status": None, "work_hours": None, "is_early_leave": False}
    result = {
        **base,
        "punch_date": punch_date,
        "effective_punch_in_time": effective_in,
        "effective_punch_out_time": effective_out,
        "effective_status": effective_status,
        "effective_work_hours": effective_work_hours,
        "effective_is_early_leave": effective_is_early_leave,
        "is_missing_punch_out": is_missing_punch_out,
        "is_adjusted": is_adjusted,
        "has_changes": has_changes,
        "has_punched_in": bool(effective_in),
        "has_punched_out": bool(effective_out),
    }
    if user is not None:
        result["user_id"] = user["id"]
        result["employee_no"] = user.get("employee_no")
        result["user_name"] = user.get("name")
        result["department_id"] = user.get("department_id")
        result["department_name"] = user.get("department_name")
    return result


async def resolve_range(user_ids: list[int], start_date: str, end_date: str) -> list[dict]:
    """批次解析多位使用者在指定區間內的生效出勤列。涵蓋範圍：
    ① 有原始出勤列的日子（實際打卡，或曠職排程已補寫的 absent 列）；
    ② 有已核准整天請假的日子（即使當天完全沒有出勤列——例如未來日期的已核准年假，
       這正是 v1.5 廢除核准時 UPSERT 之後，讀取端必須自行合成的情境）；
    ③ 有已核准補打卡的日子（同樣可能沒有既有出勤列——忘記整天打卡、直接核准
       「上下班都補」的申請）。
    範圍外、三者皆無的日期不會出現在結果中（不做全月曆合成）。
    """
    if not user_ids:
        return []

    tz = app_settings.APP_TIMEZONE

    # v1.6 效能優化：以下 9 個查詢彼此互不依賴（都只需要一開始就有的 user_ids／
    # start_date／end_date／tz），原本依序 await 在資料庫延遲較高的部署環境下
    # （如前後端跨區）會疊加成 9 倍延遲；改用 asyncio.gather() 併發送出，
    # 總耗時趨近於其中最慢的一個查詢，而非全部加總。純屬效能調整，回傳資料
    # 與後續判定邏輯完全不變。
    (
        work_settings,
        virtual_now,
        raw_rows,
        users,
        approved_punches,
        leave_rows,
        holiday_dates_list,
        all_punch_requests,
        all_leave_rows,
    ) = await asyncio.gather(
        settings_repository.get_settings(),
        get_virtual_now(),
        attendance_repository.find_by_users_in_range(user_ids, start_date, end_date),
        user_repository.find_by_ids(user_ids),
        punch_request_repository.find_approved_in_range(user_ids, start_date, end_date),
        leave_request_repository.find_approved_intervals_in_range(user_ids, start_date, end_date, tz),
        holiday_repository.find_dates_in_range(start_date, end_date),
        punch_request_repository.find_target_dates_in_range(user_ids, start_date, end_date),
        leave_request_repository.find_any_status_intervals_in_range(user_ids, start_date, end_date, tz),
    )

    today = get_business_date(virtual_now, tz=tz)
    full_day_threshold = daily_work_hours(work_settings)

    users_by_id = {u["id"]: u for u in users}

    punch_by_key = {(p["user_id"], p["target_date"]): p for p in approved_punches}

    intervals_by_user: dict[int, list[tuple]] = defaultdict(list)
    for lr in leave_rows:
        intervals_by_user[lr["user_id"]].append((lr["start_time"], lr["end_time"]))

    leave_hours_by_key: dict[tuple[int, str], float] = defaultdict(float)
    for lr in leave_rows:
        by_day = calculate_leave_hours_by_day(lr["start_time"], lr["end_time"], work_settings, tz, holiday_dates=set())
        for d, hours in by_day.items():
            if start_date <= d <= end_date:
                leave_hours_by_key[(lr["user_id"], d)] += hours

    holiday_dates = set(holiday_dates_list)

    def _is_workday(d: str) -> bool:
        return not is_weekend(d) and d not in holiday_dates

    raw_by_key = {(r["user_id"], r["punch_date"]): r for r in raw_rows}

    # v1.6：不論狀態的補打卡／請假申請目標日期，供標記 has_changes 使用
    # （對照上面 punch_by_key／intervals_by_user 只收已核准，這裡刻意收全部狀態）。
    change_dates_by_user: dict[int, set[str]] = defaultdict(set)
    for p in all_punch_requests:
        change_dates_by_user[p["user_id"]].add(p["target_date"])

    for lr in all_leave_rows:
        lr_start = to_taipei(lr["start_time"], tz)
        lr_end = to_taipei(lr["end_time"], tz)
        start_str = max(f"{lr_start.year:04d}-{lr_start.month:02d}-{lr_start.day:02d}", start_date)
        end_str = min(f"{lr_end.year:04d}-{lr_end.month:02d}-{lr_end.day:02d}", end_date)
        if start_str <= end_str:
            change_dates_by_user[lr["user_id"]].update(_dates_between(start_str, end_str))

    keys = set(raw_by_key.keys()) | set(punch_by_key.keys())
    for key, hours in leave_hours_by_key.items():
        if hours + 1e-9 >= full_day_threshold:
            keys.add(key)

    results = []
    for user_id, punch_date in keys:
        user = users_by_id.get(user_id)
        if user is None:
            continue
        full_day_hours = leave_hours_by_key.get((user_id, punch_date))
        is_full_day = full_day_hours is not None and full_day_hours + 1e-9 >= full_day_threshold
        results.append(
            resolve_row(
                punch_date=punch_date,
                raw_row=raw_by_key.get((user_id, punch_date)),
                approved_punch_request=punch_by_key.get((user_id, punch_date)),
                leave_intervals=intervals_by_user.get(user_id, ()),
                full_day_leave_hours=full_day_hours if is_full_day else None,
                work_settings=work_settings,
                tz=tz,
                workday=_is_workday(punch_date),
                today=today,
                user=user,
                has_changes=punch_date in change_dates_by_user.get(user_id, ()),
            )
        )

    results.sort(key=lambda r: (r["punch_date"], r.get("user_name") or ""), reverse=True)
    return results


async def resolve_raw_range(user_ids: list[int], start_date: str, end_date: str) -> list[dict]:
    """回傳純原始出勤列（不合併任何已核准申請），附上使用者中繼資料，
    供批 E「匯出原始出勤資料」使用——這裡刻意不呼叫 resolve_row()，因為
    「原始」的定義就是完全不受任何申請單影響，混進生效值判定反而是自相矛盾。
    """
    if not user_ids:
        return []

    raw_rows = await attendance_repository.find_by_users_in_range(user_ids, start_date, end_date)
    users = await user_repository.find_by_ids(user_ids)
    users_by_id = {u["id"]: u for u in users}

    results = []
    for row in raw_rows:
        user = users_by_id.get(row["user_id"])
        if user is None:
            continue
        results.append({
            **row,
            "employee_no": user.get("employee_no"),
            "user_name": user.get("name"),
            "department_id": user.get("department_id"),
            "department_name": user.get("department_name"),
        })

    results.sort(key=lambda r: (r["punch_date"], r.get("user_name") or ""), reverse=True)
    return results


async def resolve_one(user_id: int, punch_date: str) -> dict | None:
    """解析單一使用者、單一日期的生效出勤（供 get_today() 等單日查詢使用）。
    找不到任何原始列、也沒有任何已核准申請涵蓋當天時，回傳 None——
    呼叫端據此判斷「今天完全還沒有任何紀錄」。
    """
    rows = await resolve_range([user_id], punch_date, punch_date)
    return rows[0] if rows else None
