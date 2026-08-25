"""≒ Node 版 attendance.lateBoundary.test.js。SPEC §9.3 必測邊界：遲到判定。

v1.6：判定粒度由「秒」改為「分鐘」——原本以秒為粒度比較，會出現同一個「9 點 10 分」
因為秒數不同判成不同結果的矛盾（實測回報：09:10:40 判遲到、09:10:00 判正常）。
截止時刻改成「分鐘」語意：deadline 那一分鐘之內（不論秒數）都算 normal，下一分鐘
才算 late。
"""
from datetime import datetime, timezone

from app.services.attendance import judge_status
from app.utils.clock import set_virtual_now

TIMEZONE = "Asia/Taipei"
DEFAULT_SETTINGS = {"work_start_time": "09:00:00", "grace_period_minutes": 10}


def taipei_time(hms: str) -> datetime:
    return datetime.fromisoformat(f"2026-03-04T{hms}+08:00")


def test_normal_early():
    assert judge_status(taipei_time("08:30:00"), DEFAULT_SETTINGS, TIMEZONE) == "normal"


def test_normal_within_grace():
    assert judge_status(taipei_time("09:05:00"), DEFAULT_SETTINGS, TIMEZONE) == "normal"


def test_normal_exactly_at_deadline():
    assert judge_status(taipei_time("09:10:00"), DEFAULT_SETTINGS, TIMEZONE) == "normal"


def test_normal_anywhere_within_deadline_minute_regardless_of_seconds():
    """實測回報的 bug：同一個「9 點 10 分」不該因為秒數不同判成不同結果。"""
    assert judge_status(taipei_time("09:10:40"), DEFAULT_SETTINGS, TIMEZONE) == "normal"
    assert judge_status(taipei_time("09:10:59"), DEFAULT_SETTINGS, TIMEZONE) == "normal"


def test_late_at_next_minute_after_deadline():
    assert judge_status(taipei_time("09:11:00"), DEFAULT_SETTINGS, TIMEZONE) == "late"


def test_zero_grace_period():
    no_grace = {"work_start_time": "09:00:00", "grace_period_minutes": 0}
    assert judge_status(taipei_time("09:00:00"), no_grace, TIMEZONE) == "normal"
    assert judge_status(taipei_time("09:00:59"), no_grace, TIMEZONE) == "normal"
    assert judge_status(taipei_time("09:01:00"), no_grace, TIMEZONE) == "late"


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def test_settings_change_takes_effect_immediately(client):
    """管理者將寬限由 10 改為 0 後打卡 → 判定使用新設定（不使用快取）。

    打卡時間戳一律經 get_virtual_now()（見批次三 #19），已不再受 freeze_time 影響，
    改用 set_virtual_now() 把展示虛擬時鐘直接撥到 2026-08-24（週一）09:05 台北時間。
    """
    await set_virtual_now(datetime(2026, 8, 24, 1, 5, tzinfo=timezone.utc))

    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    first = await client.post(
        "/attendance/punch-in", headers={"Authorization": f"Bearer {employee_token}"}
    )
    assert first.json()["attendance"]["status"] == "normal"

    admin_token = await _login(client, "admin@demo.com", "Admin123!")
    settings_res = await client.put(
        "/settings",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "work_start_time": "09:00", "work_end_time": "18:00", "grace_period_minutes": 0,
            "lunch_start_time": "12:00", "lunch_end_time": "13:00",
        },
    )
    assert settings_res.status_code == 200

    manager_token = await _login(client, "manager@demo.com", "Manager123!")
    second = await client.post(
        "/attendance/punch-in", headers={"Authorization": f"Bearer {manager_token}"}
    )
    assert second.json()["attendance"]["status"] == "late"
