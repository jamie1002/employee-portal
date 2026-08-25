"""≒ Node 版 services/demoSeed.js。"""
import asyncio
from pathlib import Path

import bcrypt

from app.db_scripts.backfill_history import run_backfill
from app.services.attendance import calculate_work_hours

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
    from datetime import datetime, timezone
    from zoneinfo import ZoneInfo

    punch_date = "2000-01-01"
    tz = ZoneInfo("Asia/Taipei")
    in_h, in_m = (int(p) for p in punch_in_hm.split(":"))
    out_h, out_m = (int(p) for p in punch_out_hm.split(":"))
    punch_in_time = datetime(2000, 1, 1, in_h, in_m, tzinfo=tz).astimezone(timezone.utc)
    punch_out_time = datetime(2000, 1, 1, out_h, out_m, tzinfo=tz).astimezone(timezone.utc)
    return calculate_work_hours(punch_in_time, punch_out_time, punch_date, DEMO_SETTINGS, "Asia/Taipei", True)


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
    return sql


async def run_seed(conn) -> None:
    seed_sql = await build_seed_sql()
    await conn.execute(seed_sql)
    # 批次三 #20：歷史出勤回填，必須併入這裡而非獨立腳本，否則每次重置都會被上面的
    # TRUNCATE 清空（見 backfill_history.py 開頭說明）。
    await run_backfill(conn)
