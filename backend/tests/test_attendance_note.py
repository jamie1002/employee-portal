"""v1.6 批 E：當日出勤備註（POST /attendance/today/note）。

晚下班提示彈窗選擇「算作處理私人事務」時呼叫，由伺服器端寫入固定文字，供人資
列印出勤紀錄時查核當天留那麼晚的原因。不接受前端傳入內容，也不開放事後修改。
"""
from datetime import datetime, timezone

from app.repositories import attendance as attendance_repository
from app.utils.clock import set_virtual_now


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def test_mark_note_writes_fixed_text(client):
    await set_virtual_now(datetime(2026, 8, 24, 1, 0, tzinfo=timezone.utc))  # 台北 09:00
    token = await _login(client, "employee@demo.com", "Employee123!")
    await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})

    res = await client.post("/attendance/today/note", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert res.json()["attendance"]["note"] == "處理私人事務"

    today_res = await client.get("/attendance/today", headers={"Authorization": f"Bearer {token}"})
    assert today_res.json()["attendance"]["note"] == "處理私人事務"


async def test_mark_note_without_attendance_returns_400(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post("/attendance/today/note", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "NO_ATTENDANCE_TODAY"


async def test_set_note_survives_subsequent_upsert(db):
    """upsert_attendance() 的 UPDATE 不含 note 欄位，同一天後續寫入原始打卡事實
    （例如下班打卡）不得清除既有備註。"""
    now = datetime(2026, 8, 24, 1, 0, tzinfo=timezone.utc)
    punch_date = "2026-08-24"
    await attendance_repository.upsert_attendance(3, punch_date, now, None, "normal", None, now)
    await attendance_repository.set_note(3, punch_date, "處理私人事務", now)

    await attendance_repository.upsert_attendance(3, punch_date, now, now, "normal", 8.0, now)
    record = await attendance_repository.find_by_user_and_date(3, punch_date)
    assert record["note"] == "處理私人事務"


async def test_punch_out_response_includes_late_threshold(client):
    """下班打卡回應須帶 normal_work_end／late_punch_out_threshold，供前端判斷是否
    跳出晚下班提示，不再依賴前端寫死的固定小時數。"""
    await set_virtual_now(datetime(2026, 8, 24, 1, 0, tzinfo=timezone.utc))  # 台北 09:00
    token = await _login(client, "employee@demo.com", "Employee123!")
    await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})

    await set_virtual_now(datetime(2026, 8, 24, 9, 0, tzinfo=timezone.utc))  # 台北 17:00
    res = await client.post("/attendance/punch-out", headers={"Authorization": f"Bearer {token}"})
    body = res.json()["attendance"]

    assert body["normal_work_end"] is not None
    assert body["late_punch_out_threshold"] is not None

    from datetime import datetime as dt

    normal_end = dt.fromisoformat(body["normal_work_end"].replace("Z", "+00:00"))
    threshold = dt.fromisoformat(body["late_punch_out_threshold"].replace("Z", "+00:00"))
    assert (threshold - normal_end).total_seconds() == 3600
