"""批次三 #21：匯出模組。"""
import openpyxl
import io


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def test_column_selection_returns_only_selected_columns(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post(
        "/exports/employees",
        headers={"Authorization": f"Bearer {token}"},
        json={"columns": ["name", "email"]},
    )
    assert res.status_code == 200
    data = res.json()
    assert [c["key"] for c in data["columns"]] == ["name", "email"]
    assert all(len(row) == 2 for row in data["rows"])


async def test_employees_export_includes_employee_no_by_default(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post("/exports/employees", headers={"Authorization": f"Bearer {token}"}, json={})
    assert res.status_code == 200
    keys = [c["key"] for c in res.json()["columns"]]
    assert "employee_no" in keys


async def test_manager_department_scope_forced_ignores_client_filter(client):
    """manager 傳入別部門的 department_id 也會被後端覆蓋成自己的部門（見批次三 #21 明確要求）。"""
    token = await _login(client, "manager@demo.com", "Manager123!")  # 部門主管，department_id=1
    res = await client.post(
        "/exports/employees",
        headers={"Authorization": f"Bearer {token}"},
        json={"filters": {"department_id": 2}, "columns": ["name", "department_name"]},
    )
    assert res.status_code == 200
    rows = res.json()["rows"]
    assert len(rows) > 0
    assert all(row[1] == "資訊部" for row in rows)


async def test_employee_export_returns_403(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post("/exports/employees", headers={"Authorization": f"Bearer {token}"}, json={})
    assert res.status_code == 403


async def test_attendance_export_date_range_filter(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post(
        "/exports/attendance",
        headers={"Authorization": f"Bearer {token}"},
        json={"filters": {"start_date": "2026-08-01", "end_date": "2026-08-23"}, "columns": ["punch_date"]},
    )
    assert res.status_code == 200
    for row in res.json()["rows"]:
        assert "2026-08-01" <= row[0] <= "2026-08-23"


async def test_invalid_column_rejected(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post(
        "/exports/employees",
        headers={"Authorization": f"Bearer {token}"},
        json={"columns": ["password_hash"]},
    )
    assert res.status_code == 400


async def test_unknown_kind_returns_400(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post("/exports/not-a-real-kind", headers={"Authorization": f"Bearer {token}"}, json={})
    assert res.status_code == 400


async def test_xlsx_download_readable_by_openpyxl(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post(
        "/exports/employees?format=xlsx",
        headers={"Authorization": f"Bearer {token}"},
        json={"columns": ["employee_no", "name"]},
    )
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert "attachment" in res.headers["content-disposition"]

    workbook = openpyxl.load_workbook(io.BytesIO(res.content))
    sheet = workbook.active
    header = [cell.value for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
    assert header == ["員工編號", "姓名"]
    assert sheet.max_row >= 2  # 至少一筆資料列 + 表頭


async def test_room_bookings_export(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post(
        "/exports/room-bookings",
        headers={"Authorization": f"Bearer {token}"},
        json={"columns": ["room_name", "booked_by_name", "status"]},
    )
    assert res.status_code == 200
    assert [c["key"] for c in res.json()["columns"]] == ["room_name", "booked_by_name", "status"]


# ------------------------------------------------------------------------
# v1.4 需求二.1：主管匯出權限分流
# ------------------------------------------------------------------------

async def test_manager_room_bookings_export_not_department_restricted(client):
    """manager 匯出場地借用不受部門限制，指定別部門也照樣放行（與 employees／attendance 不同）。"""
    token = await _login(client, "manager@demo.com", "Manager123!")  # department_id=1
    res = await client.post(
        "/exports/room-bookings",
        headers={"Authorization": f"Bearer {token}"},
        json={"filters": {"department_id": 2}, "columns": ["room_name", "department_name"]},
    )
    assert res.status_code == 200


async def test_manager_attendance_export_department_scope_forced(client):
    token = await _login(client, "manager@demo.com", "Manager123!")  # department_id=1
    res = await client.post(
        "/exports/attendance",
        headers={"Authorization": f"Bearer {token}"},
        json={"filters": {"department_id": 2}, "columns": ["user_name", "department_name"]},
    )
    assert res.status_code == 200
    rows = res.json()["rows"]
    assert len(rows) > 0
    assert all(row[1] == "資訊部" for row in rows)


async def test_manager_without_department_forbidden_on_employees_and_attendance(client, db):
    """department_id IS NULL 的 manager 若被放行等同全公司匯出，是既有漏洞，v1.4 修正為直接 403。"""
    await db.execute("UPDATE users SET department_id = NULL WHERE email = 'manager@demo.com'")
    token = await _login(client, "manager@demo.com", "Manager123!")

    employees_res = await client.post(
        "/exports/employees", headers={"Authorization": f"Bearer {token}"}, json={}
    )
    assert employees_res.status_code == 403

    attendance_res = await client.post(
        "/exports/attendance", headers={"Authorization": f"Bearer {token}"}, json={}
    )
    assert attendance_res.status_code == 403

    # 場地借用不受此限制影響。
    room_res = await client.post(
        "/exports/room-bookings", headers={"Authorization": f"Bearer {token}"}, json={}
    )
    assert room_res.status_code == 200


async def test_manager_attendance_user_id_outside_department_forbidden(client):
    """manager 指定 user_id 篩選出勤，該員工不屬於自己部門時回 403（比照 attendance_changes 既有寫法）。"""
    token = await _login(client, "manager@demo.com", "Manager123!")  # 部門 1
    res = await client.post(
        "/exports/attendance",
        headers={"Authorization": f"Bearer {token}"},
        json={"filters": {"user_id": 7}, "columns": ["user_name"]},  # user 7 屬於部門 2
    )
    assert res.status_code == 403


async def test_manager_attendance_user_id_within_department_allowed(client):
    token = await _login(client, "manager@demo.com", "Manager123!")  # 部門 1
    res = await client.post(
        "/exports/attendance",
        headers={"Authorization": f"Bearer {token}"},
        json={"filters": {"user_id": 3}, "columns": ["user_name"]},  # user 3 屬於部門 1
    )
    assert res.status_code == 200


async def test_attendance_export_reflects_effective_value_after_approved_punch_request(client, db):
    """v1.5：出勤匯出改走生效值解析——已核准補打卡覆蓋後，匯出的上下班時間應反映
    申請單的值，即使當天原始出勤列完全不存在（見 attendance_effective.resolve_range()）。
    """
    from datetime import datetime, timezone

    from app.utils.pg_types import pg_date

    target_date = "2026-07-01"  # 週三，落在種子資料既有情境之外，避免互相干擾。
    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date(target_date))
    await db.execute("DELETE FROM punch_requests WHERE user_id = 3 AND target_date = $1", pg_date(target_date))
    await db.execute(
        """INSERT INTO punch_requests (user_id, target_date, type, requested_in_time, requested_out_time,
                                        reason, status, reviewer_id, review_note, reviewed_at, created_at)
           VALUES (3, $1, 'both', $2, $3, '測試', 'approved', 2, '核准', $3, $2)""",
        pg_date(target_date),
        datetime(2026, 7, 1, 1, 0, tzinfo=timezone.utc),
        datetime(2026, 7, 1, 10, 0, tzinfo=timezone.utc),
    )

    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post(
        "/exports/attendance",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "filters": {"user_id": 3, "start_date": target_date, "end_date": target_date},
            "columns": ["punch_date", "effective_punch_in_time", "effective_punch_out_time", "effective_status", "is_adjusted"],
        },
    )
    assert res.status_code == 200
    row = res.json()["rows"][0]
    assert row[1] == "2026-07-01 09:00:00"
    assert row[2] == "2026-07-01 18:00:00"
    assert row[3] == "normal"
    assert row[4] == "是"


# ------------------------------------------------------------------------
# v1.5 批 E：出勤匯出拆成三個獨立類型
# ------------------------------------------------------------------------

async def test_attendance_raw_export_shows_original_punch_times_unaffected_by_approval(client, db):
    """attendance-raw 匯出的是原始打卡事實，即使當天有已核准補打卡覆蓋，
    原始出勤列（若存在）也完全不受影響——這裡刻意選一個沒有原始出勤列的日子，
    驗證 attendance-raw 不會像 attendance 一樣合成生效值，正確回傳空欄位。"""
    from datetime import datetime, timezone

    from app.utils.pg_types import pg_date

    target_date = "2026-07-02"
    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date(target_date))
    await db.execute("DELETE FROM punch_requests WHERE user_id = 3 AND target_date = $1", pg_date(target_date))
    await db.execute(
        """INSERT INTO punch_requests (user_id, target_date, type, requested_in_time, requested_out_time,
                                        reason, status, reviewer_id, review_note, reviewed_at, created_at)
           VALUES (3, $1, 'both', $2, $3, '測試', 'approved', 2, '核准', $3, $2)""",
        pg_date(target_date),
        datetime(2026, 7, 2, 1, 0, tzinfo=timezone.utc),
        datetime(2026, 7, 2, 10, 0, tzinfo=timezone.utc),
    )

    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post(
        "/exports/attendance-raw",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "filters": {"user_id": 3, "start_date": target_date, "end_date": target_date},
            "columns": ["punch_date", "punch_in_time", "punch_out_time", "status"],
        },
    )
    assert res.status_code == 200
    assert res.json()["rows"] == []  # 沒有原始出勤列，attendance-raw 不合成任何資料


async def test_attendance_raw_export_reflects_actual_punch_regardless_of_approval(client, db):
    """已核准補打卡覆蓋的日子，若原本就有真實打卡紀錄，attendance-raw 應顯示
    原始打卡時間，不受核准影響（對照 attendance 生效值改讀申請單的值）。"""
    from datetime import datetime, timezone

    from app.utils.pg_types import pg_date

    target_date = "2026-07-03"
    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date(target_date))
    await db.execute("DELETE FROM punch_requests WHERE user_id = 3 AND target_date = $1", pg_date(target_date))
    await db.execute(
        """INSERT INTO attendances (user_id, punch_date, punch_in_time, punch_out_time, status, work_hours)
           VALUES (3, $1, $2, $3, 'late', 7.5)""",
        pg_date(target_date),
        datetime(2026, 7, 3, 1, 25, tzinfo=timezone.utc),
        datetime(2026, 7, 3, 10, 0, tzinfo=timezone.utc),
    )
    await db.execute(
        """INSERT INTO punch_requests (user_id, target_date, type, requested_in_time,
                                        reason, status, reviewer_id, review_note, reviewed_at, created_at)
           VALUES (3, $1, 'in', $2, '測試', 'approved', 2, '核准', $2, $2)""",
        pg_date(target_date),
        datetime(2026, 7, 3, 1, 0, tzinfo=timezone.utc),
    )

    token = await _login(client, "admin@demo.com", "Admin123!")

    raw_res = await client.post(
        "/exports/attendance-raw",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "filters": {"user_id": 3, "start_date": target_date, "end_date": target_date},
            "columns": ["punch_in_time", "status"],
        },
    )
    assert raw_res.status_code == 200
    raw_row = raw_res.json()["rows"][0]
    assert raw_row[0] == "2026-07-03 09:25:00"  # 原始打卡時間不受核准影響
    assert raw_row[1] == "late"

    effective_res = await client.post(
        "/exports/attendance",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "filters": {"user_id": 3, "start_date": target_date, "end_date": target_date},
            "columns": ["effective_punch_in_time", "effective_status"],
        },
    )
    assert effective_res.status_code == 200
    effective_row = effective_res.json()["rows"][0]
    assert effective_row[0] == "2026-07-03 09:00:00"  # 生效值改讀已核准申請單
    assert effective_row[1] == "normal"


async def test_attendance_export_includes_note_column(client, db):
    """v1.6 批 E：出勤（生效值）與出勤（原始打卡）兩種匯出類型都須包含備註欄位，
    供人資列印出勤紀錄時查核晚下班的原因。"""
    from datetime import datetime, timezone

    from app.utils.pg_types import pg_date

    target_date = "2026-07-04"
    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date(target_date))
    await db.execute(
        """INSERT INTO attendances (user_id, punch_date, punch_in_time, punch_out_time, status, work_hours, note)
           VALUES (3, $1, $2, $3, 'normal', 8, '處理私人事務')""",
        pg_date(target_date),
        datetime(2026, 7, 4, 1, 0, tzinfo=timezone.utc),
        datetime(2026, 7, 4, 11, 0, tzinfo=timezone.utc),
    )

    token = await _login(client, "admin@demo.com", "Admin123!")

    for kind in ("attendance", "attendance-raw"):
        res = await client.post(
            f"/exports/{kind}",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "filters": {"user_id": 3, "start_date": target_date, "end_date": target_date},
                "columns": ["punch_date", "note"],
            },
        )
        assert res.status_code == 200, kind
        assert res.json()["rows"][0][1] == "處理私人事務", kind


async def test_attendance_changes_export_includes_reviewer_and_period(client, db):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post(
        "/exports/attendance-changes",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "filters": {"user_id": 3, "start_date": "2026-08-01", "end_date": "2026-08-23"},
            "columns": ["employee_no", "request_type", "period", "detail", "status", "reviewer_name"],
        },
    )
    assert res.status_code == 200
    rows = res.json()["rows"]
    assert len(rows) > 0
    assert all(row[0] == "EMP2026003" for row in rows)
    assert all(row[1] in ("補打卡申請", "請假申請") for row in rows)


async def test_manager_scope_forced_on_new_attendance_kinds(client):
    """v1.5 批 E：manager 的部門範圍限制須套用到新增的兩個出勤匯出類型，
    不能因為新增 kind 字面值而漏掉（_scope_filters() 的既有陷阱）。"""
    token = await _login(client, "manager@demo.com", "Manager123!")  # 部門 1

    raw_res = await client.post(
        "/exports/attendance-raw",
        headers={"Authorization": f"Bearer {token}"},
        json={"filters": {"department_id": 2}, "columns": ["user_name", "department_name"]},
    )
    assert raw_res.status_code == 200
    assert all(row[1] == "資訊部" for row in raw_res.json()["rows"])

    changes_res = await client.post(
        "/exports/attendance-changes",
        headers={"Authorization": f"Bearer {token}"},
        json={"filters": {"department_id": 2, "user_id": 7}, "columns": ["user_name"]},  # user 7 屬於部門 2
    )
    assert changes_res.status_code == 403
