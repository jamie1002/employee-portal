"""批次三 #20：歷史出勤回填（2026-05-01 ~ 2026-08-23）。

必須併入 demo_seed.py 的流程（由 run_seed() 呼叫）——否則每次 POST /api/demo/reset
的 TRUNCATE 會把回填資料清光，展示環境重置後歷史紀錄就消失了。

比例固定：normal 85%、late 8%、absent 2%、已核准請假 5%——用固定種子的
random.Random(42) 而非模組層級共用的 random，確保每次重置展示資料都產出完全相同的
歷史紀錄，展示效果才穩定可預期（不會這次重置某員工在某天遲到、下次重置又變成別天）。

工時／請假時數不手刻 literal，一律呼叫既有的 calculate_work_hours()／
calculate_leave_hours_by_day()，確保回填資料永遠跟正式的工時計算規則同步。

與 absent_auto_mark 的 60 天回溯視窗重疊的區段（8/24 往前 60 天＝6/25 起）、
以及近兩週示範出勤（seed SQL 已寫入 user_id=3 的 8/11~8/23），都靠
INSERT ... ON CONFLICT (user_id, punch_date) DO NOTHING 天然相容，不會互相覆蓋。

全部算完後才用 unnest() 一次性批次寫入（而非每天一次 conn.execute()）：這個函式在
每次展示資料重置、以及本專案每一個 pytest 測試的 fixture 重置時都會整套重跑一次，
8 位使用者 × 約 80 個工作日 = 數百列，逐列來回資料庫在測試套件規模下會明顯拖慢
整體執行時間，故改用陣列參數換一次網路來回。

v1.4：不再排除 admin（見需求六.2），管理者帳號現在也會有回填的歷史出勤紀錄；
回填出的 attendances 同時寫入 original_punch_in_time／original_punch_out_time，
回填出的已核准請假同時補上 reviewer_id／reviewed_at（見需求六.3，已核准不可無審核者）。
"""
import random
from datetime import date, timedelta

from app.services.attendance import calculate_work_hours, judge_status
from app.services.leave_hours import calculate_leave_hours_by_day
from app.utils.datetime_utils import zoned_time_to_utc
from app.utils.pg_types import pg_date

BACKFILL_START = date(2026, 5, 1)
BACKFILL_END = date(2026, 8, 23)
RANDOM_SEED = 42
TZ = "Asia/Taipei"

# 累積機率門檻：normal 85%、late 8%、absent 2%、其餘 5% 為已核准請假。
_NORMAL_THRESHOLD = 0.85
_LATE_THRESHOLD = 0.93
_ABSENT_THRESHOLD = 0.95

LEAVE_TYPES = ["特別休假", "事假", "病假"]
LEAVE_REASONS = {"特別休假": "安排個人行程", "事假": "個人事務", "病假": "身體不適就醫"}


def _iter_workdays(start: date, end: date, holiday_dates: set[str]):
    current = start
    while current <= end:
        if current.isoweekday() < 6 and current.isoformat() not in holiday_dates:
            yield current
        current += timedelta(days=1)


def _time_to_hm(time_str: str) -> tuple[int, int]:
    hour, minute = str(time_str).split(":")[:2]
    return int(hour), int(minute)


def _build_punch_day(user_id: int, workday: date, work_settings: dict, in_offset: int, out_offset: int) -> tuple:
    punch_date = workday.isoformat()
    work_start_hour, work_start_minute = _time_to_hm(work_settings["work_start_time"])
    work_end_hour, work_end_minute = _time_to_hm(work_settings["work_end_time"])

    in_total = work_start_hour * 60 + work_start_minute + in_offset
    punch_in_time = zoned_time_to_utc(workday.year, workday.month, workday.day, in_total // 60, in_total % 60, TZ)

    out_total = work_end_hour * 60 + work_end_minute + out_offset
    punch_out_time = zoned_time_to_utc(workday.year, workday.month, workday.day, out_total // 60, out_total % 60, TZ)

    status = judge_status(punch_in_time, work_settings, TZ)
    work_hours = calculate_work_hours(punch_in_time, punch_out_time, punch_date, work_settings, TZ, True)
    # original_punch_in_time／original_punch_out_time 與 punch_in_time／punch_out_time 同值：
    # 回填資料一律模擬「真的有打卡」的情境，沒有補打卡覆蓋的概念。
    return (user_id, pg_date(punch_date), punch_in_time, punch_out_time, status, work_hours, punch_in_time, punch_out_time)


def _build_full_day_leave(user_id: int, workday: date, leave_type: str, work_settings: dict, reviewer_id: int) -> tuple | None:
    punch_date = workday.isoformat()
    start_time = zoned_time_to_utc(workday.year, workday.month, workday.day, 9, 0, TZ)
    end_time = zoned_time_to_utc(workday.year, workday.month, workday.day, 18, 0, TZ)

    by_day = calculate_leave_hours_by_day(start_time, end_time, work_settings, TZ, holiday_dates=set())
    hours = round(by_day.get(punch_date, 0.0) * 100) / 100
    if hours <= 0:
        return None
    return (user_id, pg_date(punch_date), start_time, end_time, hours, leave_type, reviewer_id)


def _reviewer_for(user: dict, department_managers: dict[int, int]) -> int:
    """已核准的請假／補打卡不可沒有審核者（見 v1.4 需求六.3）。優先取該員工所屬部門的
    主管；查不到（無部門、或該員工本身就是部門主管，不能自審）時退回 admin（id=1），
    admin 對自己送出的申請本就有自審豁免（見 SPEC §3.2）。
    """
    manager_id = department_managers.get(user["department_id"])
    if manager_id and manager_id != user["id"]:
        return manager_id
    return 1


async def run_backfill(conn) -> None:
    work_settings = dict(
        await conn.fetchrow(
            """SELECT work_start_time, work_end_time, grace_period_minutes, lunch_start_time, lunch_end_time
               FROM system_settings WHERE id = 1"""
        )
    )
    holiday_dates = {
        r["d"] for r in await conn.fetch("SELECT to_char(holiday_date, 'YYYY-MM-DD') AS d FROM holidays")
    }
    # 不再排除 admin：管理者帳號也該有歷史出勤紀錄可供展示（見 v1.4 需求六.2）。
    users = await conn.fetch("SELECT id, hire_date, department_id FROM users ORDER BY id")
    department_managers = {
        r["id"]: r["manager_id"] for r in await conn.fetch("SELECT id, manager_id FROM departments")
    }

    rng = random.Random(RANDOM_SEED)
    grace_minutes = work_settings["grace_period_minutes"]

    attendance_rows: list[tuple] = []
    leave_rows: list[tuple] = []

    for user in users:
        start = max(BACKFILL_START, user["hire_date"])
        if start > BACKFILL_END:
            continue  # 到職日晚於整個回填視窗（如展示資料裡剛到職的新人），沒有歷史可回填。

        reviewer_id = _reviewer_for(user, department_managers)

        for workday in _iter_workdays(start, BACKFILL_END, holiday_dates):
            roll = rng.random()

            if roll < _NORMAL_THRESHOLD:
                in_offset = rng.randint(0, grace_minutes)
                out_offset = rng.randint(0, 20)
                attendance_rows.append(_build_punch_day(user["id"], workday, work_settings, in_offset, out_offset))
            elif roll < _LATE_THRESHOLD:
                in_offset = rng.randint(grace_minutes + 1, grace_minutes + 35)
                out_offset = rng.randint(0, 20)
                attendance_rows.append(_build_punch_day(user["id"], workday, work_settings, in_offset, out_offset))
            elif roll < _ABSENT_THRESHOLD:
                attendance_rows.append((user["id"], pg_date(workday.isoformat()), None, None, "absent", None, None, None))
            else:
                leave_type = rng.choice(LEAVE_TYPES)
                built = _build_full_day_leave(user["id"], workday, leave_type, work_settings, reviewer_id)
                if built:
                    leave_rows.append(built)

    if attendance_rows:
        await conn.execute(
            """INSERT INTO attendances (
                 user_id, punch_date, punch_in_time, punch_out_time, status, work_hours,
                 original_punch_in_time, original_punch_out_time
               )
               SELECT * FROM unnest(
                 $1::int[], $2::date[], $3::timestamptz[], $4::timestamptz[], $5::varchar[], $6::numeric[],
                 $7::timestamptz[], $8::timestamptz[]
               )
               ON CONFLICT (user_id, punch_date) DO NOTHING""",
            [r[0] for r in attendance_rows],
            [r[1] for r in attendance_rows],
            [r[2] for r in attendance_rows],
            [r[3] for r in attendance_rows],
            [r[4] for r in attendance_rows],
            [r[5] for r in attendance_rows],
            [r[6] for r in attendance_rows],
            [r[7] for r in attendance_rows],
        )

    if leave_rows:
        # 已核准請假：leave_requests 逐筆保留（reason 依 leave_type 對應，不能放進 unnest 陣列的
        # 同一組型別），故這裡改用固定欄位順序展開；reason 直接查表帶入。
        # reviewer_id 為必填（已核准不可無審核者），reviewed_at 以請假開始時間近似——
        # 回填資料無從得知真正的審核時間點，用同一個時間點是最合理的近似值。
        reasons = [LEAVE_REASONS[r[5]] for r in leave_rows]
        await conn.execute(
            """INSERT INTO leave_requests (user_id, leave_type, start_time, end_time, hours, reason, status, created_at, reviewer_id, reviewed_at)
               SELECT u, lt, st, et, h, rs, 'approved', st, rv, st
               FROM unnest(
                 $1::int[], $2::varchar[], $3::timestamptz[], $4::timestamptz[], $5::numeric[], $6::text[], $7::int[]
               ) AS t(u, lt, st, et, h, rs, rv)""",
            [r[0] for r in leave_rows],
            [r[5] for r in leave_rows],
            [r[2] for r in leave_rows],
            [r[3] for r in leave_rows],
            [r[4] for r in leave_rows],
            reasons,
            [r[6] for r in leave_rows],
        )
        # 比照 leave_request.on_approve() 的整天請假規則：直接把當天出勤蓋成 on_leave。
        await conn.execute(
            """INSERT INTO attendances (user_id, punch_date, status, work_hours)
               SELECT u, d, 'on_leave', h FROM unnest($1::int[], $2::date[], $3::numeric[]) AS t(u, d, h)
               ON CONFLICT (user_id, punch_date) DO NOTHING""",
            [r[0] for r in leave_rows],
            [r[1] for r in leave_rows],
            [r[4] for r in leave_rows],
        )
