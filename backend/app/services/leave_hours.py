"""≒ Node 版 services/leaveHours.service.js。"""
from datetime import datetime, timedelta

from app.utils.datetime_utils import to_taipei, zoned_time_to_utc


def _time_string_to_seconds(time_string) -> int:
    parts = str(time_string).split(":")
    hour = int(parts[0])
    minute = int(parts[1])
    second = int(parts[2]) if len(parts) > 2 else 0
    return hour * 3600 + minute * 60 + second


def _seconds_to_hm(seconds: int) -> tuple[int, int]:
    return seconds // 3600, (seconds % 3600) // 60


def calculate_leave_hours_by_day(
    start_time: datetime, end_time: datetime, work_settings: dict, tz: str, holiday_dates: set[str] | None = None
) -> dict[str, float]:
    """純函式。將請假區間依台北時區逐日切分，跳過週六日與 holiday_dates 內的國定假日，
    每個工作日先扣掉午休區間（見 work_settings 的 lunch_start_time／lunch_end_time，
    未提供時預設 12:00–13:00）再計入與表定工時的交集——切成
    [work_start, lunch_start] 與 [lunch_end, work_end] 兩段分別取交集後相加，
    不是拿整個 work_start~work_end 直接相減（那樣會把午休也算進請假時數）。

    回傳 {日期字串: 當日時數} 的對照表（僅含有交集的工作日），供
    calculate_leave_hours() 加總、也供請假核准後逐日 UPSERT attendances 使用
    （見 leave_request.py 的 on_approve，兩處共用同一份逐日拆解，避免各自維護一套）。

    注意：這裡的午休區間是固定的（依表定時間，不隨實際打卡時間浮動）——請假時數計算
    沒有實際打卡時間可據以浮動午休，這點與 attendance 的浮動午休計算（見
    attendance.py 的 compute_normal_work_end）刻意不同，不是不一致的 bug。
    """
    holiday_dates = holiday_dates or set()
    start_parts = to_taipei(start_time, tz)
    end_parts = to_taipei(end_time, tz)

    work_start_hour, work_start_minute = _seconds_to_hm(_time_string_to_seconds(work_settings["work_start_time"]))
    work_end_hour, work_end_minute = _seconds_to_hm(_time_string_to_seconds(work_settings["work_end_time"]))
    lunch_start_hour, lunch_start_minute = _seconds_to_hm(
        _time_string_to_seconds(work_settings.get("lunch_start_time") or "12:00")
    )
    lunch_end_hour, lunch_end_minute = _seconds_to_hm(
        _time_string_to_seconds(work_settings.get("lunch_end_time") or "13:00")
    )

    by_day: dict[str, float] = {}
    from datetime import date as date_cls

    cursor = date_cls(start_parts.year, start_parts.month, start_parts.day)
    last_day = date_cls(end_parts.year, end_parts.month, end_parts.day)

    while cursor <= last_day:
        day_of_week = cursor.weekday()  # Monday=0 ... Sunday=6
        date_str = cursor.strftime("%Y-%m-%d")

        if day_of_week < 5 and date_str not in holiday_dates:
            day_work_start = zoned_time_to_utc(cursor.year, cursor.month, cursor.day, work_start_hour, work_start_minute, tz)
            day_work_end = zoned_time_to_utc(cursor.year, cursor.month, cursor.day, work_end_hour, work_end_minute, tz)
            day_lunch_start = zoned_time_to_utc(cursor.year, cursor.month, cursor.day, lunch_start_hour, lunch_start_minute, tz)
            day_lunch_end = zoned_time_to_utc(cursor.year, cursor.month, cursor.day, lunch_end_hour, lunch_end_minute, tz)

            day_total = timedelta(0)
            for segment_start, segment_end in ((day_work_start, day_lunch_start), (day_lunch_end, day_work_end)):
                lo = max(start_time, segment_start)
                hi = min(end_time, segment_end)
                if hi > lo:
                    day_total += hi - lo

            if day_total > timedelta(0):
                # 刻意不在這裡四捨五入：calculate_leave_hours() 需要加總「原始值」後只在最終
                # 總和做一次四捨五入，逐日先各自四捨五入再加總會累積微小誤差；
                # on_approve() 寫入單一日期的 work_hours 時才在該處對單日數值四捨五入。
                by_day[date_str] = day_total.total_seconds() / 3600

        cursor += timedelta(days=1)

    return by_day


def calculate_leave_hours(
    start_time: datetime, end_time: datetime, work_settings: dict, tz: str, holiday_dates: set[str] | None = None
) -> float:
    """純函式：calculate_leave_hours_by_day() 的原始逐日時數加總後再四捨五入至小數點後兩位。"""
    by_day = calculate_leave_hours_by_day(start_time, end_time, work_settings, tz, holiday_dates)
    return round(sum(by_day.values()) * 100) / 100


def calculate_overtime_hours(start_time: datetime, end_time: datetime) -> float:
    """純函式：加班時數為區間長度，以 30 分鐘為單位無條件捨去（v1.5 修正）——
    使用者實測回報 18:40 加班到 21:10 應為完整 2.5 小時，但 v1.4 鎖死起訖時間須
    對齊整點／半點會直接擋下這筆真實加班區間。改為輸入端不限制，時數計算時捨去
    到 30 分鐘：150 分鐘 → 2.5 小時；29 分鐘這種不足半小時的零頭不計入。
    刻意不扣除週末，與請假時數計算規則不共用。
    """
    minutes = (end_time - start_time).total_seconds() / 60
    half_hour_units = int(minutes // 30)
    return half_hour_units / 2
