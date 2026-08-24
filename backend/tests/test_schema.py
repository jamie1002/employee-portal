"""≒ Node 版 schema.test.js。直接對 PostgreSQL schema 的約束與觸發器做驗證。"""
import asyncio

import asyncpg
import pytest

from datetime import datetime

from app.utils.pg_types import pg_date


def _dt(s):
    return datetime.fromisoformat(s)


async def test_all_nine_tables_exist(db):
    rows = await db.fetch(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
    )
    names = {r["table_name"] for r in rows}
    expected = {
        "departments", "users", "system_settings", "attendances", "punch_requests",
        "leave_requests", "overtime_requests", "rooms", "room_bookings",
    }
    assert expected.issubset(names)


async def test_timestamp_columns_have_timezone(db):
    rows = await db.fetch(
        """SELECT table_name, column_name, data_type FROM information_schema.columns
           WHERE table_schema = 'public' AND data_type LIKE 'timestamp%'"""
    )
    assert len(rows) > 0
    for row in rows:
        assert row["data_type"] == "timestamp with time zone", f"{row['table_name']}.{row['column_name']}"


async def test_time_and_date_column_types(db):
    time_col = await db.fetchrow(
        """SELECT data_type FROM information_schema.columns
           WHERE table_name = 'system_settings' AND column_name = 'work_start_time'"""
    )
    assert time_col["data_type"] == "time without time zone"

    date_col = await db.fetchrow(
        """SELECT data_type FROM information_schema.columns
           WHERE table_name = 'attendances' AND column_name = 'punch_date'"""
    )
    assert date_col["data_type"] == "date"


async def test_duplicate_attendance_same_day_raises_unique_violation(db):
    # 批次三 #20 的歷史回填涵蓋 5/1~8/23，這兩天可能已有回填資料，故插入前都先清空，
    # 避免撞到既有列而非測試真正要驗證的唯一性約束本身。
    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date("2026-06-01"))
    await db.execute("INSERT INTO attendances (user_id, punch_date) VALUES (3, $1)", pg_date("2026-06-01"))

    with pytest.raises(asyncpg.UniqueViolationError):
        await db.execute("INSERT INTO attendances (user_id, punch_date) VALUES (3, $1)", pg_date("2026-06-01"))

    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date("2026-06-02"))
    await db.execute("INSERT INTO attendances (user_id, punch_date) VALUES (3, $1)", pg_date("2026-06-02"))
    check = await db.fetch("SELECT id FROM attendances WHERE user_id = 3 AND punch_date IN ($1, $2)", pg_date("2026-06-01"), pg_date("2026-06-02"))
    assert len(check) == 2


async def test_overlapping_confirmed_booking_raises_exclusion_violation(db):
    await db.execute("DELETE FROM room_bookings WHERE room_id = 1")
    await db.execute(
        "INSERT INTO room_bookings (room_id, user_id, title, start_time, end_time) VALUES (1, 3, 'A', $1, $2)",
        _dt("2026-06-10T01:00:00+00:00"), _dt("2026-06-10T03:00:00+00:00"),
    )
    with pytest.raises(asyncpg.ExclusionViolationError):
        await db.execute(
            "INSERT INTO room_bookings (room_id, user_id, title, start_time, end_time) VALUES (1, 3, 'B', $1, $2)",
            _dt("2026-06-10T02:00:00+00:00"), _dt("2026-06-10T04:00:00+00:00"),
        )


async def test_back_to_back_booking_succeeds(db):
    await db.execute("DELETE FROM room_bookings WHERE room_id = 2")
    await db.execute(
        "INSERT INTO room_bookings (room_id, user_id, title, start_time, end_time) VALUES (2, 3, 'A', $1, $2)",
        _dt("2026-06-11T01:00:00+00:00"), _dt("2026-06-11T03:00:00+00:00"),
    )
    await db.execute(
        "INSERT INTO room_bookings (room_id, user_id, title, start_time, end_time) VALUES (2, 3, 'B', $1, $2)",
        _dt("2026-06-11T03:00:00+00:00"), _dt("2026-06-11T05:00:00+00:00"),
    )
    count = await db.fetchrow("SELECT COUNT(*) AS count FROM room_bookings WHERE room_id = 2")
    assert count["count"] == 2


async def test_cancelled_slot_allows_new_confirmed_booking(db):
    await db.execute("DELETE FROM room_bookings WHERE room_id = 3")
    row = await db.fetchrow(
        "INSERT INTO room_bookings (room_id, user_id, title, start_time, end_time) VALUES (3, 3, 'A', $1, $2) RETURNING id",
        _dt("2026-06-12T01:00:00+00:00"), _dt("2026-06-12T03:00:00+00:00"),
    )
    await db.execute("UPDATE room_bookings SET status = 'cancelled' WHERE id = $1", row["id"])
    await db.execute(
        "INSERT INTO room_bookings (room_id, user_id, title, start_time, end_time) VALUES (3, 3, 'B', $1, $2)",
        _dt("2026-06-12T01:00:00+00:00"), _dt("2026-06-12T03:00:00+00:00"),
    )
    confirmed = await db.fetchrow("SELECT COUNT(*) AS count FROM room_bookings WHERE room_id = 3 AND status = 'confirmed'")
    assert confirmed["count"] == 1


async def test_deleting_department_with_members_keeps_members(db):
    dept = await db.fetchrow("INSERT INTO departments (name) VALUES ('待刪部門') RETURNING id")
    user = await db.fetchrow(
        "INSERT INTO users (name, email, password_hash, role, department_id) "
        "VALUES ('暫時員工', 'temp-schema-test@test.local', 'x', 'employee', $1) RETURNING id",
        dept["id"],
    )
    await db.execute("DELETE FROM departments WHERE id = $1", dept["id"])
    check = await db.fetchrow("SELECT department_id FROM users WHERE id = $1", user["id"])
    assert check["department_id"] is None


async def test_updated_at_changes_on_update_via_trigger(db):
    row = await db.fetchrow("SELECT id, updated_at FROM departments LIMIT 1")
    await asyncio.sleep(0.05)
    await db.execute("UPDATE departments SET name = name WHERE id = $1", row["id"])
    after = await db.fetchrow("SELECT updated_at FROM departments WHERE id = $1", row["id"])
    assert after["updated_at"] > row["updated_at"]


async def test_seed_data_demo_accounts_settings_rooms_department_manager(db):
    admin = await db.fetchrow("SELECT role FROM users WHERE email = 'admin@demo.com'")
    assert admin["role"] == "admin"

    settings = await db.fetchrow("SELECT work_start_time FROM system_settings WHERE id = 1")
    assert str(settings["work_start_time"]) == "09:00:00"

    rooms = await db.fetchrow("SELECT COUNT(*) AS count FROM rooms")
    assert rooms["count"] == 4

    dept = await db.fetchrow(
        "SELECT d.manager_id FROM departments d JOIN users u ON u.id = d.manager_id WHERE u.email = 'manager@demo.com'"
    )
    assert dept is not None
