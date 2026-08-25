"""≒ Node 版 services/attendance.service.js。"""
from datetime import datetime, timedelta

from app.config.settings import settings
from app.repositories import attendance as attendance_repository
from app.repositories import leave_request as leave_request_repository
from app.repositories import settings as settings_repository
from app.services.leave_hours import calculate_leave_hours_by_day
from app.services.workday import is_workday
from app.utils.app_error import AppError
from app.utils.clock import get_virtual_now
from app.utils.datetime_utils import get_business_date, to_taipei, zoned_time_to_utc

OVERTIME_REST = timedelta(minutes=30)


def _time_string_to_seconds(time_string) -> int:
    parts = str(time_string).split(":")
    hour = int(parts[0])
    minute = int(parts[1])
    second = int(parts[2]) if len(parts) > 2 else 0
    return hour * 3600 + minute * 60 + second


def _seconds_to_hm(seconds: int) -> tuple[int, int]:
    return seconds // 3600, (seconds % 3600) // 60


def _floor_minute(moment: datetime) -> datetime:
    """工時計算一律以「分」為最小粒度：實際打卡時間帶秒（例如展示虛擬時鐘設定後，
    實際打卡落在設定值之後幾十毫秒），直接相減會得出 2.99 小時這類與人工填表直覺
    不符的數字（v1.5 修正）。所有接受 punch_in_time／punch_out_time 的純函式都在
    入口自行截斷，不依賴呼叫端記得先處理。"""
    return moment.replace(second=0, microsecond=0)


def _scheduled_start(punch_date: str, work_settings: dict, tz: str) -> datetime:
    year, month, day = (int(p) for p in punch_date.split("-"))
    hour, minute = _seconds_to_hm(_time_string_to_seconds(work_settings["work_start_time"]))
    return zoned_time_to_utc(year, month, day, hour, minute, tz)


def _scheduled_end(punch_date: str, work_settings: dict, tz: str) -> datetime:
    year, month, day = (int(p) for p in punch_date.split("-"))
    hour, minute = _seconds_to_hm(_time_string_to_seconds(work_settings["work_end_time"]))
    return zoned_time_to_utc(year, month, day, hour, minute, tz)


def _scheduled_lunch(punch_date: str, work_settings: dict, tz: str) -> tuple[datetime, datetime]:
    """表定午休起訖（不含浮動偏移）。集中解析點——v1.4 時期 `compute_expected_start()`
    與 `_floating_lunch_window()` 各自重複解析 `lunch_start_time`／`lunch_end_time`，
    v1.5 統一改呼叫這裡，減少下次調整午休相關邏輯時漏改其中一處的風險。"""
    year, month, day = (int(p) for p in punch_date.split("-"))
    lunch_start_hour, lunch_start_minute = _seconds_to_hm(
        _time_string_to_seconds(work_settings["lunch_start_time"])
    )
    lunch_end_hour, lunch_end_minute = _seconds_to_hm(
        _time_string_to_seconds(work_settings["lunch_end_time"])
    )
    return (
        zoned_time_to_utc(year, month, day, lunch_start_hour, lunch_start_minute, tz),
        zoned_time_to_utc(year, month, day, lunch_end_hour, lunch_end_minute, tz),
    )


def compute_arrival_delay(
    punch_in_time: datetime,
    punch_date: str,
    work_settings: dict,
    tz: str,
    expected_start: datetime | None = None,
) -> timedelta:
    """純函式：到班延遲量（v1.5 新增）——正常工時結束時間與浮動午休窗共用的唯一
    延遲來源，上限固定為 `grace_period_minutes`（跟遲到寬限同一組設定，不新增欄位）。

    錨點預設為 `expected_start`（None 時為表定上班時間，含 compute_expected_start()
    的請假調整）；若打卡時間已達「表定」午休開始（不是浮動後的午休，避免循環依賴），
    錨點改為 max(expected_start, 表定午休結束)——這代表「早上沒到的部分是損失掉，
    不會把整個上午的缺席都遞延成下午的延遲」。例：無請假、12:02 到班（尚未過表定
    午休結束）→ 錨點推到 13:00、延遲 clamp 為 0，正常工時結束仍是表定下班時間；
    13:20 到班（已過午休）→ 錨點 13:00、延遲 20 分鐘，封頂在寬限分鐘數。
    延遲為負（提早到班）clamp 為 0。
    """
    punch_in_time = _floor_minute(punch_in_time)
    if expected_start is None:
        expected_start = _scheduled_start(punch_date, work_settings, tz)
    else:
        expected_start = _floor_minute(expected_start)

    lunch_start, lunch_end = _scheduled_lunch(punch_date, work_settings, tz)
    anchor = expected_start
    if punch_in_time >= lunch_start:
        anchor = max(anchor, lunch_end)

    delay = punch_in_time - anchor
    if delay < timedelta(0):
        return timedelta(0)
    grace = timedelta(minutes=work_settings["grace_period_minutes"])
    return min(delay, grace)


def compute_expected_start(
    punch_date: str, work_settings: dict, tz: str, leave_intervals: tuple = ()
) -> datetime:
    """純函式：當日「應到班時間」——v1.4 需求五.4 新增概念，供遲到判定／浮動午休共用同一個
    基準（見 judge_status()、_floating_lunch_window()）。

    表定上班時間開始，往後跳過當日已核准請假中「從應到班時間起連續涵蓋」的區間（只有
    從一早就涵蓋的請假才會延後到班基準；中午才開始的假、或跟上班時間不相鄰的假不影響
    這裡，維持既有的遲到判定行為）；跳完後若剛好落在表定午休區間內，再跳到午休結束——
    半天假下午回來上班，中間本來就有一段午休，不該被算成「遲到」。

    無請假時回傳值恆等於表定 work_start_time，所有既有呼叫端行為完全不變。
    """
    year, month, day = (int(p) for p in punch_date.split("-"))
    day_start = zoned_time_to_utc(year, month, day, 0, 0, tz)
    day_end = day_start + timedelta(days=1)

    cursor = _scheduled_start(punch_date, work_settings, tz)

    clamped_intervals = sorted(
        (max(start, day_start), min(end, day_end)) for start, end in leave_intervals
    )

    changed = True
    while changed:
        changed = False
        for start, end in clamped_intervals:
            if start <= cursor < end:
                cursor = end
                changed = True

    lunch_start, lunch_end = _scheduled_lunch(punch_date, work_settings, tz)
    if lunch_start <= cursor < lunch_end:
        cursor = lunch_end

    return cursor


def compute_leave_hours_for_date(
    punch_date: str, leave_intervals: list[tuple[datetime, datetime]], work_settings: dict, tz: str
) -> float:
    """純函式：加總當日所有已核准請假區間與表定工時的交集時數（沿用 leave_hours.py 的
    calculate_leave_hours_by_day() 逐段交集邏輯，確保跟請假時數計算規則永遠同步）。
    傳入的 punch_date 呼叫端已保證是工作日，故這裡不需要 holiday_dates。
    """
    total = 0.0
    for start, end in leave_intervals:
        by_day = calculate_leave_hours_by_day(start, end, work_settings, tz, holiday_dates=set())
        total += by_day.get(punch_date, 0.0)
    return total


def judge_status(
    punch_in_time: datetime, work_settings: dict, tz: str, expected_start: datetime | None = None
) -> str:
    """純函式。判定邊界為 <=：punch_in_time 等於截止時刻仍視為 normal。僅適用於工作日。

    expected_start 為 None 時採用表定上班時間（沿用既有以「當地時間之時分秒」為準的判斷，
    不受呼叫端的 punch_date 影響）；有提供時（見 compute_expected_start()，通常是當日有
    從一早就涵蓋的已核准請假）直接以完整時間點比較，deadline = expected_start + 寬限分鐘。

    兩種路徑都先截斷微秒再比較：舊版以「時分秒」為準的判斷本就只有整秒精度（
    datetime.second 不含微秒），展示虛擬時鐘用 set_virtual_now() 設定後，實際打卡時間
    會比設定值晚幾十毫秒（HTTP 請求處理耗時），若改用微秒精度比較會讓剛好卡在邊界的
    打卡被誤判遲到，必須維持與舊版一致的整秒精度。
    """
    if expected_start is not None:
        deadline = (expected_start + timedelta(minutes=work_settings["grace_period_minutes"])).replace(microsecond=0)
        return "normal" if punch_in_time.replace(microsecond=0) <= deadline else "late"

    parts = to_taipei(punch_in_time, tz)
    punch_in_seconds = parts.hour * 3600 + parts.minute * 60 + parts.second
    deadline_seconds = _time_string_to_seconds(work_settings["work_start_time"]) + work_settings["grace_period_minutes"] * 60
    return "normal" if punch_in_seconds <= deadline_seconds else "late"


def judge_early_leave(
    punch_out_time: datetime | None, normal_end: datetime | None, work_settings: dict, workday: bool
) -> bool:
    """純函式：早退判定（v1.4 需求五.3）。非工作日、尚未下班打卡、或無「正常工時結束時間」
    可比較（如尚未上班打卡）一律視為不早退。午休緩衝時間比照上下班共用同一個
    grace_period_minutes（使用者明示不新增獨立設定欄位）：
    punch_out_time < normal_end − grace_period_minutes 才判定早退。截斷微秒再比較的理由
    同 judge_status()：避免展示虛擬時鐘的實際打卡時間比設定值晚幾十毫秒，讓剛好卡在
    邊界的下班打卡被誤判早退。
    """
    if not workday or not punch_out_time or normal_end is None:
        return False
    grace = timedelta(minutes=work_settings["grace_period_minutes"])
    threshold = (normal_end - grace).replace(microsecond=0)
    return _floor_minute(punch_out_time) < threshold


def _floating_lunch_window(
    punch_in_time: datetime,
    punch_date: str,
    work_settings: dict,
    tz: str,
    expected_start: datetime | None = None,
) -> tuple[datetime, datetime]:
    """午休區間跟隨到班延遲量浮動（見批次三 #16；v1.5 起偏移量改用
    `compute_arrival_delay()`，不再是未封頂的原始偏移——延遲超過寬限分鐘的部分視為
    已經錯過表定午休，不會把午休窗一路往後推到深夜，詳見 README 技術決策）。
    """
    lunch_start, lunch_end = _scheduled_lunch(punch_date, work_settings, tz)
    offset = compute_arrival_delay(punch_in_time, punch_date, work_settings, tz, expected_start)
    return lunch_start + offset, lunch_end + offset


def _daily_target(work_settings: dict, leave_hours: float = 0.0) -> timedelta:
    """當日應工作時數＝表定工時 − 表定午休時長（跟著 lunch_start_time／lunch_end_time
    連動，不硬編碼固定 1 小時：管理者若把午休設為非 1 小時，這裡的扣除量會同步跟著變）
    − 當日已核准請假時數。"""
    lunch_seconds = _time_string_to_seconds(work_settings["lunch_end_time"]) - _time_string_to_seconds(
        work_settings["lunch_start_time"]
    )
    total_seconds = _time_string_to_seconds(work_settings["work_end_time"]) - _time_string_to_seconds(
        work_settings["work_start_time"]
    )
    target = timedelta(seconds=total_seconds) - timedelta(seconds=lunch_seconds) - timedelta(hours=leave_hours)
    return target if target > timedelta(0) else timedelta(0)


def daily_work_hours(work_settings: dict) -> float:
    """純函式：一個工作日等於幾小時，供 leave_quota 換算「天」為「小時」使用。"""
    return _daily_target(work_settings).total_seconds() / 3600


def compute_normal_work_end(
    punch_in_time: datetime,
    punch_date: str,
    work_settings: dict,
    tz: str,
    expected_start: datetime | None = None,
    leave_hours: float = 0.0,
) -> datetime:
    """純函式：彈性工時下「今天的正常工時結束時間」，取以下兩者較早者（v1.5 重訂）：

    1. **封頂式**：`表定下班時間 + min(到班延遲量, grace_period_minutes)`——這是實際
       生效的規則：到班延遲最多只遞延寬限分鐘數的正常工時，超過寬限的遲到不會讓正常
       工時跟著整段往後平移（v1.4 舊版直接從 punch_in_time 累積滿應工時、沒有任何
       上限，會讓極晚到班的人正常工時算到半夜；也會讓 09:23 上班／18:23 下班這種
       輕微遲到被完整計滿 8 小時，兩者都不符合預期）。
    2. **累積式**（沿用 v1.3 批次三 #16 的邏輯）：從實際 `punch_in_time` 起累積滿
       「當日應工作時數」，自動跳過浮動午休區間（`_floating_lunch_window()`，其偏移量
       同樣改用封頂後的到班延遲量）。這一項存在的理由是下午請假、上午提早離開的情境
       ——例如下午已請假 5 小時、09:02 上班、12:02 下班，累積式會正確給出 12:02（做滿
       扣假後剩餘的 3 小時就下班，不是早退），單靠封頂式（18:00＋延遲）算不出這件事。

    取兩者較小值：多數情境下封頂式較小（限制遲到的影響範圍），下午請假走完全天工時
    的情境則累積式較小（提早算出當天已做完）。
    """
    punch_in_time = _floor_minute(punch_in_time)
    if expected_start is None:
        expected_start = _scheduled_start(punch_date, work_settings, tz)
    else:
        expected_start = _floor_minute(expected_start)

    delay = compute_arrival_delay(punch_in_time, punch_date, work_settings, tz, expected_start)
    capped_end = _scheduled_end(punch_date, work_settings, tz) + delay

    target = _daily_target(work_settings, leave_hours)
    lunch_start, lunch_end = _floating_lunch_window(punch_in_time, punch_date, work_settings, tz, expected_start)

    if lunch_end <= punch_in_time:
        cumulative_end = punch_in_time + target
    else:
        before_lunch = lunch_start - punch_in_time
        if before_lunch >= target:
            cumulative_end = punch_in_time + target
        else:
            cumulative_end = lunch_end + (target - before_lunch)

    return min(capped_end, cumulative_end)


def compute_overtime_eligible_start(
    punch_in_time: datetime,
    punch_date: str,
    work_settings: dict,
    tz: str,
    workday: bool = True,
    expected_start: datetime | None = None,
    leave_hours: float = 0.0,
) -> datetime:
    """純函式：加班需與正常工時間隔至少 30 分鐘。非工作日沒有「正常工時」，
    整段在班時間都待認列，故直接以上班時間本身作為起點。
    """
    if not workday:
        return punch_in_time
    normal_end = compute_normal_work_end(punch_in_time, punch_date, work_settings, tz, expected_start, leave_hours)
    return normal_end + OVERTIME_REST


def _effective_work(
    from_time: datetime,
    to_time: datetime,
    punch_date: str,
    tz: str,
    work_settings: dict,
    expected_start: datetime | None = None,
) -> timedelta:
    from_time = _floor_minute(from_time)
    to_time = _floor_minute(to_time)
    if to_time <= from_time:
        return timedelta(0)
    # from_time 即當日的 punch_in_time：午休區間以此為基準浮動（見 _floating_lunch_window）。
    lunch_start, lunch_end = _floating_lunch_window(from_time, punch_date, work_settings, tz, expected_start)
    duration = to_time - from_time
    overlap_start = max(from_time, lunch_start)
    overlap_end = min(to_time, lunch_end)
    if overlap_end > overlap_start:
        duration -= overlap_end - overlap_start
    return duration


def calculate_work_hours(
    punch_in_time: datetime | None,
    punch_out_time: datetime | None,
    punch_date: str,
    work_settings: dict,
    tz: str,
    workday: bool = True,
    expected_start: datetime | None = None,
    leave_hours: float = 0.0,
) -> float | None:
    """純函式：算出當日 attendances.work_hours——只反映「正常工時」部分，扣除浮動午休。
    工作日時，超過「正常工時結束時間」的部分不計入，需另外送加班申請經審核才算數。
    非工作日整段扣午休後的有效時間都計入，全部視為待認列的加班時間。

    v1.5：入口即把 punch_in_time／punch_out_time 截斷到分鐘（見 `_floor_minute()`）——
    實際打卡時間帶秒數，直接相減會得出 2.99 小時這類與人工填表直覺不符的數字。
    """
    if not punch_in_time or not punch_out_time:
        return None

    punch_in_time = _floor_minute(punch_in_time)
    punch_out_time = _floor_minute(punch_out_time)

    capped_out_time = punch_out_time
    if workday:
        normal_end = compute_normal_work_end(punch_in_time, punch_date, work_settings, tz, expected_start, leave_hours)
        if capped_out_time > normal_end:
            capped_out_time = normal_end

    duration = _effective_work(punch_in_time, capped_out_time, punch_date, tz, work_settings, expected_start)
    return round(duration.total_seconds() / 3600 * 100) / 100


def _with_punch_flags(record: dict) -> dict:
    return {
        **record,
        "has_punched_in": bool(record.get("punch_in_time")),
        "has_punched_out": bool(record.get("punch_out_time")),
    }


async def _leave_context(user_id: int, punch_date: str, work_settings: dict, tz: str, workday: bool):
    """打卡時查詢當日已核准請假，算出 expected_start／leave_hours 供狀態與工時判定使用。
    非工作日沒有這些概念的必要，直接回傳無請假的預設值。
    """
    if not workday:
        return None, 0.0
    leave_intervals = await leave_request_repository.find_approved_intervals_for_date(user_id, punch_date, tz)
    expected_start = compute_expected_start(punch_date, work_settings, tz, leave_intervals)
    leave_hours = compute_leave_hours_for_date(punch_date, leave_intervals, work_settings, tz)
    return expected_start, leave_hours


async def punch_in(user_id: int) -> dict:
    now = await get_virtual_now()
    punch_date = get_business_date(now, tz=settings.APP_TIMEZONE)
    existing = await attendance_repository.find_by_user_and_date(user_id, punch_date)
    if existing and existing.get("punch_in_time"):
        raise AppError(409, "今日已完成上班打卡", "ALREADY_PUNCHED_IN")

    work_settings = await settings_repository.get_settings()
    punch_in_time = now
    workday = await is_workday(punch_date)
    expected_start, leave_hours = await _leave_context(user_id, punch_date, work_settings, settings.APP_TIMEZONE, workday)

    status = judge_status(punch_in_time, work_settings, settings.APP_TIMEZONE, expected_start) if workday else "holiday_work"
    punch_out_time = existing.get("punch_out_time") if existing else None
    work_hours = calculate_work_hours(
        punch_in_time, punch_out_time, punch_date, work_settings, settings.APP_TIMEZONE, workday,
        expected_start=expected_start, leave_hours=leave_hours,
    )

    is_early_leave = False
    if punch_out_time:
        normal_end = compute_normal_work_end(
            punch_in_time, punch_date, work_settings, settings.APP_TIMEZONE, expected_start, leave_hours
        )
        is_early_leave = judge_early_leave(punch_out_time, normal_end, work_settings, workday)

    record = await attendance_repository.upsert_attendance(
        user_id, punch_date, punch_in_time, punch_out_time, status, work_hours, now,
        is_early_leave=is_early_leave,
    )
    return {**_with_punch_flags(record), "is_workday": workday}


async def punch_out(user_id: int) -> dict:
    now = await get_virtual_now()
    punch_date = get_business_date(now, tz=settings.APP_TIMEZONE)
    existing = await attendance_repository.find_by_user_and_date(user_id, punch_date)
    if not existing or not existing.get("punch_in_time"):
        raise AppError(400, "尚未完成上班打卡，無法進行下班打卡", "NOT_PUNCHED_IN")
    if existing.get("punch_out_time"):
        raise AppError(409, "今日已完成下班打卡", "ALREADY_PUNCHED_OUT")

    work_settings = await settings_repository.get_settings()
    punch_out_time = now
    workday = await is_workday(punch_date)
    expected_start, leave_hours = await _leave_context(user_id, punch_date, work_settings, settings.APP_TIMEZONE, workday)

    work_hours = calculate_work_hours(
        existing["punch_in_time"], punch_out_time, punch_date, work_settings, settings.APP_TIMEZONE, workday,
        expected_start=expected_start, leave_hours=leave_hours,
    )
    normal_end = compute_normal_work_end(
        existing["punch_in_time"], punch_date, work_settings, settings.APP_TIMEZONE, expected_start, leave_hours
    )
    overtime_eligible_start = compute_overtime_eligible_start(
        existing["punch_in_time"], punch_date, work_settings, settings.APP_TIMEZONE, workday,
        expected_start=expected_start, leave_hours=leave_hours,
    )
    is_early_leave = judge_early_leave(punch_out_time, normal_end, work_settings, workday)

    record = await attendance_repository.upsert_attendance(
        user_id, punch_date, existing["punch_in_time"], punch_out_time, existing["status"], work_hours, now,
        is_early_leave=is_early_leave,
    )
    return {
        **_with_punch_flags(record),
        "is_workday": workday,
        "overtime_eligible_start": overtime_eligible_start,
    }


EARLIEST_QUERY_DATE = "2000-01-01"
LATEST_QUERY_DATE = "2100-12-31"


async def get_today(user_id: int) -> dict:
    # 延遲匯入：attendance_effective.py 反向匯入本模組的純函式，模組層級互相
    # import 會循環，改在函式內匯入即可（執行到這裡時兩邊模組都已載入完成）。
    from app.services import attendance_effective

    now = await get_virtual_now()
    punch_date = get_business_date(now, tz=settings.APP_TIMEZONE)
    resolved = await attendance_effective.resolve_one(user_id, punch_date)
    workday = await is_workday(punch_date)

    if not resolved:
        return {
            "punch_date": punch_date,
            "punch_in_time": None,
            "punch_out_time": None,
            "status": None,
            "work_hours": None,
            "has_punched_in": False,
            "has_punched_out": False,
            "is_workday": workday,
        }

    return {**resolved, "is_workday": workday}


def _matches_status_filter(record: dict, status: str | None) -> bool:
    """v1.5：狀態篩選比對生效值（見 attendance_effective.py）。early_leave／
    missing_punch_out 是衍生判定，不是 status 欄位本身的列舉值，需另外比對
    對應的布林欄位；其餘直接比對 effective_status。"""
    if status is None:
        return True
    if status == "early_leave":
        return bool(record.get("effective_is_early_leave"))
    if status == "missing_punch_out":
        return bool(record.get("is_missing_punch_out"))
    return record.get("effective_status") == status


async def get_my_records(
    user_id: int, start_date=None, end_date=None, status: str | None = None, page: int = 1, page_size: int = 20
) -> dict:
    """v1.5：生效值改於讀取時 join 已核准申請單即時算出（見 attendance_effective.py），
    分頁隨之從 SQL 移到應用層——量體以「每人每月約 22 個工作日」計，全量撈回後
    切頁沒有效能疑慮（見 README 技術決策）。
    """
    from app.services import attendance_effective

    all_records = await attendance_effective.resolve_range(
        [user_id], start_date or EARLIEST_QUERY_DATE, end_date or LATEST_QUERY_DATE
    )
    filtered = [r for r in all_records if _matches_status_filter(r, status)]
    total = len(filtered)
    start = (page - 1) * page_size
    records = filtered[start : start + page_size]
    return {"records": records, "total": total, "page": page, "page_size": page_size}


async def get_all(user_id=None, department_id=None, start_date=None, end_date=None, status: str | None = None) -> list[dict]:
    from app.repositories import user as user_repository
    from app.services import attendance_effective

    if user_id:
        user_ids = [user_id]
    else:
        members = await user_repository.find_all(department_id=department_id)
        user_ids = [m["id"] for m in members]
    all_records = await attendance_effective.resolve_range(
        user_ids, start_date or EARLIEST_QUERY_DATE, end_date or LATEST_QUERY_DATE
    )
    return [r for r in all_records if _matches_status_filter(r, status)]
