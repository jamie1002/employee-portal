"""≒ Node 版 repositories/user.repository.js。"""
from app.config.db import execute, query
from app.utils.pg_types import pg_date

# 明確列出欄位、永不選取 password_hash，供回傳給 API 呼叫端的查詢共用。
PUBLIC_USER_COLUMNS = """
  u.id, u.employee_no, u.name, u.email, u.role, u.department_id, d.name AS department_name,
  u.is_first_login, u.extension_number, to_char(u.hire_date, 'YYYY-MM-DD') AS hire_date,
  u.created_at, u.updated_at
"""


async def find_by_email(email: str) -> dict | None:
    """比對不分大小寫。回傳結果含 password_hash，僅供登入驗證等後端內部流程使用。"""
    rows = await query(
        """SELECT id, name, email, password_hash, role, department_id, is_first_login, created_at, updated_at
           FROM users WHERE LOWER(email) = LOWER($1)""",
        email,
    )
    return dict(rows[0]) if rows else None


async def find_by_id(user_id: int) -> dict | None:
    """回傳結果含 password_hash，僅供後端內部流程使用。"""
    rows = await query(
        """SELECT id, name, email, password_hash, role, department_id, is_first_login, created_at, updated_at
           FROM users WHERE id = $1""",
        user_id,
    )
    return dict(rows[0]) if rows else None


async def update_password(user_id: int, password_hash: str) -> dict | None:
    """同時設定新密碼雜湊與解除首次登入狀態，避免拆成兩句造成中間狀態。"""
    rows = await query(
        """UPDATE users SET password_hash = $1, is_first_login = false, updated_at = now()
           WHERE id = $2 RETURNING id, is_first_login""",
        password_hash, user_id,
    )
    return dict(rows[0]) if rows else None


async def find_all(department_id: int | None = None) -> list[dict]:
    """供 admin 全公司查詢與 manager 部門成員查詢共用；範圍限縮由服務層決定。"""
    conditions = []
    params: list = []
    if department_id is not None:
        params.append(department_id)
        conditions.append(f"u.department_id = ${len(params)}")
    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    rows = await query(
        f"""SELECT {PUBLIC_USER_COLUMNS}
            FROM users u
            LEFT JOIN departments d ON d.id = u.department_id
            {where_clause}
            ORDER BY u.id""",
        *params,
    )
    return [dict(r) for r in rows]


async def count_by_role(role: str) -> int:
    rows = await query("SELECT COUNT(*) FROM users WHERE role = $1", role)
    return int(rows[0]["count"])


async def find_public_by_id(user_id: int) -> dict | None:
    rows = await query(
        f"SELECT {PUBLIC_USER_COLUMNS} FROM users u LEFT JOIN departments d ON d.id = u.department_id WHERE u.id = $1",
        user_id,
    )
    return dict(rows[0]) if rows else None


async def find_by_ids(user_ids: list[int]) -> list[dict]:
    """供 attendance_effective.py 批次組裝生效出勤列時取得使用者中繼資料
    （姓名／部門／員工編號）一次撈回，不逐列查詢。"""
    if not user_ids:
        return []
    rows = await query(
        f"""SELECT {PUBLIC_USER_COLUMNS} FROM users u
            LEFT JOIN departments d ON d.id = u.department_id
            WHERE u.id = ANY($1::int[])""",
        user_ids,
    )
    return [dict(r) for r in rows]


async def create(name: str, email: str, password_hash: str, role: str, department_id: int | None, employee_no_year: int) -> dict:
    """employee_no 在同一個 INSERT 內用 nextval('employee_no_seq') 產生（批次三 #22），
    不拆成「先查詢下一號、再組字串」兩步，避免併發新增使用者時序號被搶走或重複。
    """
    rows = await query(
        """INSERT INTO users (name, email, password_hash, role, department_id, is_first_login, employee_no)
           VALUES ($1, $2, $3, $4, $5, true, 'EMP' || $6 || lpad(nextval('employee_no_seq')::text, 3, '0'))
           RETURNING id""",
        name, email, password_hash, role, department_id, str(employee_no_year),
    )
    return await find_public_by_id(rows[0]["id"])


async def update(
    user_id: int,
    name: str,
    email: str,
    role: str,
    department_id: int | None,
    extension_number: str | None,
    hire_date: str | None,
) -> dict | None:
    """extension_number／hire_date 未傳（None）時保留原值（COALESCE），
    明確傳入才覆蓋——與其他欄位「整份覆蓋」語意不同，但保留舊值 fallback（見 Node 版註解）。
    """
    rows = await query(
        """UPDATE users SET
             name = $1, email = $2, role = $3, department_id = $4,
             extension_number = COALESCE($5, extension_number),
             hire_date = COALESCE($6, hire_date),
             updated_at = now()
           WHERE id = $7
           RETURNING id""",
        name, email, role, department_id, extension_number, pg_date(hire_date), user_id,
    )
    if not rows:
        return None
    return await find_public_by_id(user_id)


async def delete_by_id(user_id: int) -> bool:
    return await execute("DELETE FROM users WHERE id = $1", user_id) > 0
