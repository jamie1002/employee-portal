"""≒ Node 版 services/demoSeed.js。"""
import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import bcrypt

from app.db_scripts.backfill_history import run_backfill
from app.services.attendance import calculate_work_hours, compute_overtime_eligible_start
from app.services.leave_hours import calculate_overtime_hours
from app.utils.datetime_utils import to_taipei

_SEED_FILE = Path(__file__).resolve().parents[3] / "db" / "seed" / "001_seed.sql"

SALT_ROUNDS = 10
# 須與 db/seed/001_seed.sql 寫入 system_settings 的預設值一致（v1.5 起
# calculate_work_hours() 不再對缺漏欄位提供 fallback，這裡必須給滿全部欄位）。
DEMO_SETTINGS = {
    "work_start_time": "09:00",
    "work_end_time": "18:00",
    "lunch_start_time": "12:00",
    "lunch_end_time": "13:00",
    "grace_period_minutes": 10,
}


def _hash_sync(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=SALT_ROUNDS)).decode("utf-8")


def _demo_work_hours(punch_in_hm: str, punch_out_hm: str) -> float:
    """種子資料的出勤示範時數改由真正的 calculate_work_hours() 算出，確保永遠跟工時計算規則同步。
    日期本身不影響結果，用固定日期即可。
    """
    punch_date = "2000-01-01"
    tz = ZoneInfo("Asia/Taipei")
    in_h, in_m = (int(p) for p in punch_in_hm.split(":"))
    out_h, out_m = (int(p) for p in punch_out_hm.split(":"))
    punch_in_time = datetime(2000, 1, 1, in_h, in_m, tzinfo=tz).astimezone(timezone.utc)
    punch_out_time = datetime(2000, 1, 1, out_h, out_m, tzinfo=tz).astimezone(timezone.utc)
    return calculate_work_hours(punch_in_time, punch_out_time, punch_date, DEMO_SETTINGS, "Asia/Taipei", True)


def _demo_overtime(punch_in_hm: str, duration_hours: float) -> tuple[str, str, float]:
    """種子資料的加班申請時間改由 compute_overtime_eligible_start() 算出，確保起算點
    跟隨考勤設定連動、且必然通過 v1.5 新增的加班起算點防呆。

    v1.5 開發期間種子資料把加班開始時間寫死為 18:30／18:00，但當天出勤（09:05 上班／
    18:10 下班）算出的最早可申請時間是 18:35——種子資料自己過不了系統剛加上的防呆
    規則（實測回報：8/21 加班申請被自己的種子資料矛盾卡住）。改為以真正到班時間
    推算起算點，時數也改由 calculate_overtime_hours() 算出，不再手算 literal。

    回傳 (開始時刻 HH:MM, 結束時刻 HH:MM, 時數)，供 SQL 佔位符替換使用。日期本身不
    影響結果，用固定日期即可。
    """
    tz_name = "Asia/Taipei"
    tz = ZoneInfo(tz_name)
    punch_date = "2000-01-01"
    in_h, in_m = (int(p) for p in punch_in_hm.split(":"))
    punch_in_time = datetime(2000, 1, 1, in_h, in_m, tzinfo=tz).astimezone(timezone.utc)

    eligible_start = compute_overtime_eligible_start(punch_in_time, punch_date, DEMO_SETTINGS, tz_name, True)
    end_time = eligible_start + timedelta(hours=duration_hours)

    start_parts = to_taipei(eligible_start, tz_name)
    end_parts = to_taipei(end_time, tz_name)
    hours = calculate_overtime_hours(eligible_start, end_time, DEMO_SETTINGS, tz_name)
    return (
        f"{start_parts.hour:02d}:{start_parts.minute:02d}",
        f"{end_parts.hour:02d}:{end_parts.minute:02d}",
        hours,
    )


async def build_seed_sql() -> str:
    admin_hash, manager_hash, employee_hash, newhire_hash = await asyncio.gather(
        asyncio.to_thread(_hash_sync, "Admin123!"),
        asyncio.to_thread(_hash_sync, "Manager123!"),
        asyncio.to_thread(_hash_sync, "Employee123!"),
        asyncio.to_thread(_hash_sync, "Newhire123!"),
    )

    sql = _SEED_FILE.read_text(encoding="utf-8")
    sql = sql.replace("__ADMIN_HASH__", admin_hash)
    sql = sql.replace("__MANAGER_HASH__", manager_hash)
    sql = sql.replace("__EMPLOYEE_HASH__", employee_hash)
    sql = sql.replace("__NEWHIRE_HASH__", newhire_hash)
    sql = sql.replace("__NORMAL_WORK_HOURS__", str(_demo_work_hours("09:05", "18:10")))
    sql = sql.replace("__LATE_WORK_HOURS__", str(_demo_work_hours("09:25", "18:10")))
    # v1.5 批 F：8/10（病假被駁回、當天仍到班但較晚）與 8/17（忘記打上班卡、
    # 中午才臨時打卡）兩個劇本各自需要自己的打卡時間組合，同樣不手算 literal。
    sql = sql.replace("__SICK_DAY_LATE_WORK_HOURS__", str(_demo_work_hours("10:40", "18:10")))
    sql = sql.replace("__FORGOT_PUNCH_WORK_HOURS__", str(_demo_work_hours("14:20", "18:10")))

    # v1.6 批 C：加班申請時間改由當天出勤（09:05 上班）推算起算點，不再手算 literal。
    overtime_start, overtime_2h_end, overtime_2h_hours = _demo_overtime("09:05", 2)
    _, overtime_1h_end, overtime_1h_hours = _demo_overtime("09:05", 1)
    sql = sql.replace("__OVERTIME_START__", overtime_start)
    sql = sql.replace("__OVERTIME_2H_END__", overtime_2h_end)
    sql = sql.replace("__OVERTIME_2H_HOURS__", str(overtime_2h_hours))
    sql = sql.replace("__OVERTIME_1H_END__", overtime_1h_end)
    sql = sql.replace("__OVERTIME_1H_HOURS__", str(overtime_1h_hours))
    return sql


async def run_seed(conn) -> None:
    seed_sql = await build_seed_sql()
    await conn.execute(seed_sql)
    # 批次三 #20：歷史出勤回填，必須併入這裡而非獨立腳本，否則每次重置都會被上面的
    # TRUNCATE 清空（見 backfill_history.py 開頭說明）。
    await run_backfill(conn)
