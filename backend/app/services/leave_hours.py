"""≒ Node 版 services/leaveHours.service.js。"""
from datetime import date as date_cls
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
    每個工作日先扣掉午休區間（見 work_settings 的 lunch_start_time／lunch_end_time）
    再計入與「工作時間窗」的交集——切成
    [work_start − grace, lunch_start] 與 [lunch_end, work_end + grace] 兩段分別取
    交集後相加，不是拿整個 work_start~work_end 直接相減（那樣會把午休也算進請假時數）。

    回傳 {日期字串: 當日時數} 的對照表（僅含有交集的工作日），供
    calculate_leave_hours() 加總、也供請假核准後逐日 UPSERT attendances 使用
    （見 leave_request.py 的 on_approve，兩處共用同一份逐日拆解，避免各自維護一套）。

    v1.6：工作時間窗改套用 `grace_period_minutes` 緩衝——實測回報：11:56 上班、
    17:56 下班的人，請假 08:56–11:56 應為完整 3.00 小時，若窗口卡死在表定
    09:00–18:00，會因為 08:56 早於 09:00 而少算 4 分鐘（算出 2.93）。緩衝窗與
    出勤浮動午休共用同一組設定值，但**午休本身維持固定、不隨打卡時間浮動**
    ——請假通常是事前申請，當天沒有打卡時間可據以浮動，硬要浮動只會讓基準比
    規則本身更難解釋（這點與 attendance 的浮動午休計算，見 attendance.py 的
    compute_normal_work_end，刻意不同，不是不一致的 bug）。

    緩衝只套用在整個請假區間**真正的頭尾兩端**（第一天的上午下界、最後一天的
    下午上界），不是每一天都套用：多天請假中間、以及非頭尾邊界的那一側，
    一律用未緩衝的表定時間。否則像「週五 09:00 到週一 18:00」這種剛好卡在整點
    的多天請假，會因為週五下午與週一上午各自被誤套用緩衝而多算 20 分鐘
    （16.00 小時變成 16.33），這不是使用者要的行為——緩衝是為了容錯「差一點
    點才到／才走」的邊界打卡，不是無條件放大每一個完整工作天。
    """
    holiday_dates = holiday_dates or set()
    start_parts = to_taipei(start_time, tz)
    end_parts = to_taipei(end_time, tz)

    work_start_hour, work_start_minute = _seconds_to_hm(_time_string_to_seconds(work_settings["work_start_time"]))
    work_end_hour, work_end_minute = _seconds_to_hm(_time_string_to_seconds(work_settings["work_end_time"]))
    lunch_start_hour, lunch_start_minute = _seconds_to_hm(
        _time_string_to_seconds(work_settings["lunch_start_time"])
    )
    lunch_end_hour, lunch_end_minute = _seconds_to_hm(
        _time_string_to_seconds(work_settings["lunch_end_time"])
    )
    grace = timedelta(minutes=work_settings["grace_period_minutes"])

    by_day: dict[str, float] = {}

    first_day = date_cls(start_parts.year, start_parts.month, start_parts.day)
    last_day = date_cls(end_parts.year, end_parts.month, end_parts.day)
    cursor = first_day

    while cursor <= last_day:
        day_of_week = cursor.weekday()  # Monday=0 ... Sunday=6
        date_str = cursor.strftime("%Y-%m-%d")

        if day_of_week < 5 and date_str not in holiday_dates:
            start_grace = grace if cursor == first_day else timedelta(0)
            end_grace = grace if cursor == last_day else timedelta(0)
            day_work_start = zoned_time_to_utc(cursor.year, cursor.month, cursor.day, work_start_hour, work_start_minute, tz) - start_grace
            day_work_end = zoned_time_to_utc(cursor.year, cursor.month, cursor.day, work_end_hour, work_end_minute, tz) + end_grace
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


def calculate_overtime_hours(start_time: datetime, end_time: datetime, work_settings: dict, tz: str) -> float:
    """純函式：加班時數為區間長度扣除與表定午休重疊的部分後，以 30 分鐘為單位
    無條件捨去。

    v1.5 訂定 30 分鐘捨去：使用者實測回報 18:40 加班到 21:10 應為完整 2.5 小時，
    但 v1.4 鎖死起訖時間須對齊整點／半點會直接擋下這筆真實加班區間。改為輸入端
    不限制，時數計算時捨去到 30 分鐘：150 分鐘 → 2.5 小時；29 分鐘這種不足半
    小時的零頭不計入。

    v1.6 新增扣除午休重疊：假日出勤 08:56–20:56 這種橫跨表定午休的加班申請，
    若不扣除，會把休息時間也算成加班（多算 1 小時）。午休固定不浮動——加班
    沒有「到班時間」的概念可據以浮動，也刻意不扣除週末，與請假時數計算規則
    各自獨立不共用。
    """
    lunch_start_hour, lunch_start_minute = _seconds_to_hm(_time_string_to_seconds(work_settings["lunch_start_time"]))
    lunch_end_hour, lunch_end_minute = _seconds_to_hm(_time_string_to_seconds(work_settings["lunch_end_time"]))

    total = end_time - start_time

    start_parts = to_taipei(start_time, tz)
    end_parts = to_taipei(end_time, tz)
    cursor = date_cls(start_parts.year, start_parts.month, start_parts.day)
    last_day = date_cls(end_parts.year, end_parts.month, end_parts.day)

    while cursor <= last_day:
        lunch_start = zoned_time_to_utc(cursor.year, cursor.month, cursor.day, lunch_start_hour, lunch_start_minute, tz)
        lunch_end = zoned_time_to_utc(cursor.year, cursor.month, cursor.day, lunch_end_hour, lunch_end_minute, tz)
        overlap_start = max(start_time, lunch_start)
        overlap_end = min(end_time, lunch_end)
        if overlap_end > overlap_start:
            total -= overlap_end - overlap_start
        cursor += timedelta(days=1)

    minutes = total.total_seconds() / 60
    half_hour_units = int(minutes // 30)
    return half_hour_units / 2
