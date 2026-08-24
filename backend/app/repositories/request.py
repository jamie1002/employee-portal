"""通用申請單 repository（≒ Node 版 repositories/request.repository.js）。"""
from app.config.db import query
from app.utils.pg_types import pg_date

VALID_TABLES = {"punch_requests", "leave_requests", "overtime_requests"}
DATE_COLUMNS = {"punch_requests": "target_date"}


def _assert_valid_table(table: str) -> None:
    if table not in VALID_TABLES:
        raise ValueError(f"不合法的申請單資料表名稱：{table}")


def _select_columns(alias: str, table: str) -> str:
    date_column = DATE_COLUMNS.get(table)
    if not date_column:
        return f"{alias}.*"
    return f"{alias}.*, to_char({alias}.{date_column}, 'YYYY-MM-DD') AS {date_column}"


def _returning_columns(table: str) -> str:
    date_column = DATE_COLUMNS.get(table)
    if not date_column:
        return "*"
    return f"*, to_char({date_column}, 'YYYY-MM-DD') AS {date_column}"


async def _run(conn, text, *params):
    if conn is not None:
        return await conn.fetch(text, *params)
    return await query(text, *params)


async def create(table: str, data: dict) -> dict:
    """table 一律來自程式內部固定字面值（不接受外部輸入），字串拼接是安全的。"""
    _assert_valid_table(table)
    date_column = DATE_COLUMNS.get(table)
    if date_column and isinstance(data.get(date_column), str):
        data = {**data, date_column: pg_date(data[date_column])}
    columns = list(data.keys())
    values = list(data.values())
    placeholders = ", ".join(f"${i + 1}" for i in range(len(columns)))

    rows = await query(
        f"""INSERT INTO {table} ({', '.join(columns)})
            VALUES ({placeholders})
            RETURNING {_returning_columns(table)}""",
        *values,
    )
    return dict(rows[0])


async def find_by_id(table: str, request_id: int, conn=None) -> dict | None:
    """附帶申請人所屬部門 id（供 request_review 的部門範圍檢查使用）。"""
    _assert_valid_table(table)
    rows = await _run(
        conn,
        f"""SELECT {_select_columns('r', table)}, u.department_id AS applicant_department_id
            FROM {table} r
            JOIN users u ON u.id = r.user_id
            WHERE r.id = $1""",
        request_id,
    )
    return dict(rows[0]) if rows else None


async def find_by_user(table: str, user_id: int, status: str | None = None) -> list[dict]:
    _assert_valid_table(table)
    conditions = ["r.user_id = $1"]
    params: list = [user_id]

    if status:
        params.append(status)
        conditions.append(f"r.status = ${len(params)}")

    rows = await query(
        f"""SELECT {_select_columns('r', table)},
                   u.name AS applicant_name, d.name AS department_name, reviewer.name AS reviewer_name
            FROM {table} r
            JOIN users u ON u.id = r.user_id
            LEFT JOIN departments d ON d.id = u.department_id
            LEFT JOIN users reviewer ON reviewer.id = r.reviewer_id
            WHERE {' AND '.join(conditions)}
            ORDER BY r.created_at DESC""",
        *params,
    )
    return [dict(r) for r in rows]


async def find_pending(table: str, reviewer: dict) -> list[dict]:
    """待審清單：manager 限所屬部門，且固定排除自己送出的申請；
    admin 是唯一管理者、沒有代理人審核 admin 自己的申請，故不排除自己送出的申請。
    """
    _assert_valid_table(table)
    conditions = ["r.status = 'pending'"]
    params: list = []

    if reviewer["role"] != "admin":
        params.append(reviewer["id"])
        conditions.append(f"r.user_id <> ${len(params)}")

    if reviewer["role"] == "manager":
        params.append(reviewer["department_id"])
        conditions.append(f"u.department_id = ${len(params)}")

    rows = await query(
        f"""SELECT {_select_columns('r', table)}, u.name AS applicant_name, d.name AS department_name
            FROM {table} r
            JOIN users u ON u.id = r.user_id
            LEFT JOIN departments d ON d.id = u.department_id
            WHERE {' AND '.join(conditions)}
            ORDER BY r.created_at ASC""",
        *params,
    )
    return [dict(r) for r in rows]


async def update_review(table: str, request_id: int, status: str, reviewer_id: int, review_note: str | None, reviewed_at, conn=None) -> dict:
    """呼叫端須在交易內呼叫，確保與同一交易內其餘查詢一致提交或回滾。
    reviewed_at 由呼叫端傳入 get_virtual_now() 算出的值，不倚賴 SQL 的 now()（見批次三 #19）。
    """
    _assert_valid_table(table)
    rows = await _run(
        conn,
        f"""UPDATE {table}
            SET status = $1, reviewer_id = $2, review_note = $3, reviewed_at = $4
            WHERE id = $5
            RETURNING {_returning_columns(table)}""",
        status, reviewer_id, review_note, reviewed_at, request_id,
    )
    return dict(rows[0])
