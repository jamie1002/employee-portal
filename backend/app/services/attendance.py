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


def _scheduled_start(punch_date: str, work_settings: dict, tz: str) -> datetime:
    year, month, day = (int(p) for p in punch_date.split("-"))
    hour, minute = _seconds_to_hm(_time_string_to_seconds(work_settings["work_start_time"]))
    return zoned_time_to_utc(year, month, day, hour, minute, tz)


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

    lunch_start_hour, lunch_start_minute = _seconds_to_hm(
        _time_string_to_seconds(work_settings.get("lunch_start_time") or "12:00")
    )
    lunch_end_hour, lunch_end_minute = _seconds_to_hm(
        _time_string_to_seconds(work_settings.get("lunch_end_time") or "13:00")
    )
    lunch_start = zoned_time_to_utc(year, month, day, lunch_start_hour, lunch_start_minute, tz)
    lunch_end = zoned_time_to_utc(year, month, day, lunch_end_hour, lunch_end_minute, tz)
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
    return punch_out_time.replace(microsecond=0) < threshold


def _floating_lunch_window(
    punch_in_time: datetime,
    punch_date: str,
    work_settings: dict,
    tz: str,
    expected_start: datetime | None = None,
) -> tuple[datetime, datetime]:
    """午休區間跟隨實際 punch_in_time 浮動（見批次三 #16）：偏移量＝
    punch_in_time − 應到班時間，與「正常工時結束時間浮動」用同一個偏移量。
    偏移為負（早到）時 clamp 為 0，不把午休往前推——早到的人午休仍在表定時間開始，
    不會被推到不合理的早晨時段。

    v1.4：應到班時間改用 expected_start（見 compute_expected_start()），None 時退回
    表定 work_start_time，無請假時與 v1.3 行為完全相同。

    注意：§4.3 請假時數計算（leave_hours.py）沒有實際打卡時間可據以浮動，維持固定
    午休（讀同一組 system_settings.lunch_start_time／lunch_end_time，但不套用偏移量），
    這是刻意的差異，不是不一致的 bug（見 README 技術決策）。
    """
    year, month, day = (int(p) for p in punch_date.split("-"))

    lunch_start_hour, lunch_start_minute = _seconds_to_hm(
        _time_string_to_seconds(work_settings.get("lunch_start_time") or "12:00")
    )
    lunch_end_hour, lunch_end_minute = _seconds_to_hm(
        _time_string_to_seconds(work_settings.get("lunch_end_time") or "13:00")
    )
    base_lunch_start = zoned_time_to_utc(year, month, day, lunch_start_hour, lunch_start_minute, tz)
    base_lunch_end = zoned_time_to_utc(year, month, day, lunch_end_hour, lunch_end_minute, tz)

    if expected_start is None:
        expected_start = _scheduled_start(punch_date, work_settings, tz)

    offset = punch_in_time - expected_start
    if offset < timedelta(0):
        offset = timedelta(0)

    return base_lunch_start + offset, base_lunch_end + offset


def _daily_target(work_settings: dict, leave_hours: float = 0.0) -> timedelta:
    """當日應工作時數＝表定工時 − 表定午休時長（跟著 lunch_start_time／lunch_end_time
    連動，不再硬編碼固定 1 小時：v1.4 修正——若管理者把午休設為非 1 小時，舊版的固定
    LUNCH_BREAK 常數會跟這裡的浮動午休扣除量對不上）− 當日已核准請假時數。
    """
    lunch_seconds = _time_string_to_seconds(
        work_settings.get("lunch_end_time") or "13:00"
    ) - _time_string_to_seconds(work_settings.get("lunch_start_time") or "12:00")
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
    """純函式：從實際上班時間開始累積「當日應工作時數」（自動跳過浮動午休區間，
    見 _floating_lunch_window()），回傳累積滿的那個時間點——即彈性工時下
    「今天的正常工時結束時間」。

    v1.4：當日有從一早就涵蓋的已核准請假時，expected_start 會晚於表定 work_start_time，
    浮動後的午休窗有可能已經整段落在 punch_in_time 之前（例如上午請假、下午銜接午休
    後才來上班）——此時不需要再扣一次午休，直接以 punch_in_time + target 累加即可，
    否則會把「請假期間內本來就經過的午休」重複扣一次。
    """
    if expected_start is None:
        expected_start = _scheduled_start(punch_date, work_settings, tz)

    target = _daily_target(work_settings, leave_hours)
    lunch_start, lunch_end = _floating_lunch_window(punch_in_time, punch_date, work_settings, tz, expected_start)

    if lunch_end <= punch_in_time:
        return punch_in_time + target

    before_lunch = lunch_start - punch_in_time
    if before_lunch >= target:
        return punch_in_time + target
    return lunch_end + (target - before_lunch)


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
    """
    if not punch_in_time or not punch_out_time:
        return None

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


async def get_today(user_id: int) -> dict:
    now = await get_virtual_now()
    punch_date = get_business_date(now, tz=settings.APP_TIMEZONE)
    record = await attendance_repository.find_by_user_and_date(user_id, punch_date)
    workday = await is_workday(punch_date)

    if not record:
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

    return {**_with_punch_flags(record), "is_workday": workday}


async def get_my_records(user_id: int, start_date=None, end_date=None, page: int = 1, page_size: int = 20) -> dict:
    records = await attendance_repository.find_by_user(user_id, start_date, end_date, page, page_size)
    total = await attendance_repository.count_by_user(user_id, start_date, end_date)
    return {"records": records, "total": total, "page": page, "page_size": page_size}


async def get_all(user_id=None, department_id=None) -> list[dict]:
    return await attendance_repository.find_all(user_id, department_id)
