"""≒ Node 版 repositories/room.repository.js。"""
from app.config.db import query

ROOM_COLUMNS = "id, name, capacity, location_info, created_at"


async def find_all() -> list[dict]:
    rows = await query(f"SELECT {ROOM_COLUMNS} FROM rooms ORDER BY id")
    return [dict(r) for r in rows]


async def find_by_id(room_id: int) -> dict | None:
    rows = await query(f"SELECT {ROOM_COLUMNS} FROM rooms WHERE id = $1", room_id)
    return dict(rows[0]) if rows else None
