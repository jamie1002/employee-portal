"""≒ Node 版 repositories/department.repository.js。"""
from app.config.db import execute, query

_LIST_QUERY = """
  SELECT
    d.id,
    d.name,
    d.manager_id,
    m.name AS manager_name,
    COUNT(u.id) AS member_count,
    d.created_at,
    d.updated_at
  FROM departments d
  LEFT JOIN users m ON m.id = d.manager_id
  LEFT JOIN users u ON u.department_id = d.id
  GROUP BY d.id, m.name
  ORDER BY d.id
"""


async def find_all() -> list[dict]:
    rows = await query(_LIST_QUERY)
    return [{**dict(r), "member_count": int(r["member_count"])} for r in rows]


async def find_by_id(department_id: int) -> dict | None:
    rows = await query(
        "SELECT id, name, manager_id, created_at, updated_at FROM departments WHERE id = $1", department_id
    )
    return dict(rows[0]) if rows else None


async def create(name: str, manager_id: int | None) -> dict:
    rows = await query(
        """INSERT INTO departments (name, manager_id) VALUES ($1, $2)
           RETURNING id, name, manager_id, created_at, updated_at""",
        name, manager_id,
    )
    return dict(rows[0])


async def update(department_id: int, name: str, manager_id: int | None) -> dict | None:
    rows = await query(
        """UPDATE departments SET name = $1, manager_id = $2, updated_at = now()
           WHERE id = $3
           RETURNING id, name, manager_id, created_at, updated_at""",
        name, manager_id, department_id,
    )
    return dict(rows[0]) if rows else None


async def delete_by_id(department_id: int) -> bool:
    # 成員的 department_id 由外鍵 ON DELETE SET NULL 自動處理，成員本身不受影響。
    return await execute("DELETE FROM departments WHERE id = $1", department_id) > 0
