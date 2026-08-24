"""≒ Node 版 repositories/roomBooking.repository.js。"""
from app.config.db import execute, query
from app.utils.pg_types import pg_date

BOOKING_COLUMNS = "id, room_id, user_id, title, start_time, end_time, status, created_at, updated_at"


async def _run(conn, text, *params):
    if conn is not None:
        return await conn.fetch(text, *params)
    return await query(text, *params)


async def find_conflicts(room_id: int, start_time, end_time, conn=None) -> list[dict]:
    """重疊預檢（SPEC §4.4）：僅比對 confirmed 的既有預約，判定式須與 DB 排除約束一致
    （見 db/migrations/001_init.sql 的 no_double_booking），否則應用層與資料庫層判斷不一致。
    """
    rows = await _run(
        conn,
        """SELECT rb.id, rb.start_time, rb.end_time, u.name AS booked_by_name
           FROM room_bookings rb
           JOIN users u ON u.id = rb.user_id
           WHERE rb.room_id = $1
             AND rb.status = 'confirmed'
             AND rb.start_time < $3
             AND rb.end_time > $2
           ORDER BY rb.start_time""",
        room_id, start_time, end_time,
    )
    return [dict(r) for r in rows]


async def find_by_date(date: str, room_id: int | None = None, status: str | None = "confirmed") -> list[dict]:
    conditions = ["(rb.start_time AT TIME ZONE 'Asia/Taipei')::date = $1::date"]
    params: list = [pg_date(date)]

    if room_id:
        params.append(room_id)
        conditions.append(f"rb.room_id = ${len(params)}")
    if status:
        params.append(status)
        conditions.append(f"rb.status = ${len(params)}")

    rows = await query(
        f"""SELECT rb.id, rb.room_id, rb.user_id, rb.title, rb.start_time, rb.end_time, rb.status,
                   r.name AS room_name, u.name AS booked_by_name
            FROM room_bookings rb
            JOIN rooms r ON r.id = rb.room_id
            JOIN users u ON u.id = rb.user_id
            WHERE {' AND '.join(conditions)}
            ORDER BY rb.room_id, rb.start_time""",
        *params,
    )
    return [dict(r) for r in rows]


async def create(room_id: int, user_id: int, title: str, start_time, end_time, conn=None) -> dict:
    rows = await _run(
        conn,
        f"""INSERT INTO room_bookings (room_id, user_id, title, start_time, end_time)
            VALUES ($1, $2, $3, $4, $5)
            RETURNING {BOOKING_COLUMNS}""",
        room_id, user_id, title, start_time, end_time,
    )
    return dict(rows[0])


async def find_by_id(booking_id: int, conn=None) -> dict | None:
    rows = await _run(conn, f"SELECT {BOOKING_COLUMNS} FROM room_bookings WHERE id = $1", booking_id)
    return dict(rows[0]) if rows else None


async def cancel_by_id(booking_id: int, conn=None) -> dict | None:
    rows = await _run(
        conn,
        f"""UPDATE room_bookings SET status = 'cancelled', updated_at = now()
            WHERE id = $1
            RETURNING {BOOKING_COLUMNS}""",
        booking_id,
    )
    return dict(rows[0]) if rows else None


async def delete_by_id(booking_id: int) -> bool:
    return await execute("DELETE FROM room_bookings WHERE id = $1", booking_id) > 0
