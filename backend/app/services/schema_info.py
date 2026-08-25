"""批次三 #17：DB Schema 視覺化頁面。唯讀查詢 information_schema，僅回傳白名單內的表，
避免把 demo_clock 等內部物件暴露成系統設計。

v1.4 需求六.1：新增資料內容預覽 get_table_preview()，與既有的結構定義查詢共用同一份
ALLOWED_TABLES 白名單。
"""
from app.config.business_tables import BUSINESS_TABLES
from app.config.db import query
from app.config.settings import settings
from app.utils.app_error import AppError
from app.utils.datetime_utils import to_taipei

# 與 BUSINESS_TABLES 共用同一份白名單：兩者定義的都是「這個應用程式的業務資料表」，
# demo_clock／序列等內部物件本就不該出現在任一份清單裡。
ALLOWED_TABLES = list(BUSINESS_TABLES)

PREVIEW_ROW_LIMIT = 20


async def get_schema_overview() -> dict:
    columns_rows = await query(
        """SELECT table_name, column_name, data_type, is_nullable, column_default, ordinal_position
           FROM information_schema.columns
           WHERE table_schema = 'public' AND table_name = ANY($1::text[])
           ORDER BY table_name, ordinal_position""",
        ALLOWED_TABLES,
    )

    primary_key_rows = await query(
        """SELECT tc.table_name, kcu.column_name
           FROM information_schema.table_constraints tc
           JOIN information_schema.key_column_usage kcu
             ON tc.constraint_name = kcu.constraint_name AND tc.table_schema = kcu.table_schema
           WHERE tc.constraint_type = 'PRIMARY KEY'
             AND tc.table_schema = 'public'
             AND tc.table_name = ANY($1::text[])""",
        ALLOWED_TABLES,
    )
    primary_keys = {(r["table_name"], r["column_name"]) for r in primary_key_rows}

    foreign_key_rows = await query(
        """SELECT tc.table_name, kcu.column_name, ccu.table_name AS foreign_table_name,
                  ccu.column_name AS foreign_column_name
           FROM information_schema.table_constraints tc
           JOIN information_schema.key_column_usage kcu
             ON tc.constraint_name = kcu.constraint_name AND tc.table_schema = kcu.table_schema
           JOIN information_schema.constraint_column_usage ccu
             ON tc.constraint_name = ccu.constraint_name AND tc.table_schema = ccu.table_schema
           WHERE tc.constraint_type = 'FOREIGN KEY'
             AND tc.table_schema = 'public'
             AND tc.table_name = ANY($1::text[])""",
        ALLOWED_TABLES,
    )
    foreign_keys = {
        (r["table_name"], r["column_name"]): {"table": r["foreign_table_name"], "column": r["foreign_column_name"]}
        for r in foreign_key_rows
    }

    tables: dict[str, list[dict]] = {name: [] for name in ALLOWED_TABLES}
    for row in columns_rows:
        table_name = row["table_name"]
        column_name = row["column_name"]
        reference = foreign_keys.get((table_name, column_name))
        tables[table_name].append(
            {
                "name": column_name,
                "type": row["data_type"],
                "nullable": row["is_nullable"] == "YES",
                "default": row["column_default"],
                "is_primary_key": (table_name, column_name) in primary_keys,
                "is_foreign_key": reference is not None,
                "references": reference,
            }
        )

    return {"tables": tables}


def _to_display_value(value):
    """時間欄位一律轉成台北當地時間的可讀字串（沿用 services/export.py 的
    _to_cell_value() 慣例）；沒有時區的日期／時間型別（DATE、TIME）直接用
    isoformat()，其餘型別交給 FastAPI 預設的 JSON 編碼器處理（既有的 NUMERIC／
    BOOLEAN 欄位皆已透過此機制正常序列化，沿用同一套行為，不重複實作）。
    """
    if value is None:
        return None
    if hasattr(value, "tzinfo") and value.tzinfo is not None:
        parts = to_taipei(value, settings.APP_TIMEZONE)
        return f"{parts.year:04d}-{parts.month:02d}-{parts.day:02d} {parts.hour:02d}:{parts.minute:02d}:{parts.second:02d}"
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


async def get_table_preview(table: str) -> dict:
    """回傳指定資料表最新 20 筆資料（不分頁，見 v1.4 需求六.1 使用者決策）。

    table 名稱必須先比對 ALLOWED_TABLES 白名單才能拼進 SQL 的 FROM／ORDER BY
    子句——資料表名稱在 asyncpg 無法參數化，這個白名單檢查是唯一擋 SQL injection
    的防線，白名單外一律回 400，不得放行。
    """
    if table not in ALLOWED_TABLES:
        raise AppError(400, f"不支援的資料表：{table}", "VALIDATION_ERROR")

    column_rows = await query(
        """SELECT column_name FROM information_schema.columns
           WHERE table_schema = 'public' AND table_name = $1
           ORDER BY ordinal_position""",
        table,
    )
    column_names = [r["column_name"] for r in column_rows]

    # 大多數業務表都有遞增的 id 可排序取「最新」；holidays 是唯一例外
    # （PK 為 holiday_date），沒有 id 欄位時就不加 ORDER BY。
    order_clause = "ORDER BY id DESC" if "id" in column_names else ""
    rows = await query(f"SELECT * FROM {table} {order_clause} LIMIT {PREVIEW_ROW_LIMIT}")

    projected_rows = []
    for row in rows:
        record = dict(row)
        if table == "users" and "password_hash" in record:
            record["password_hash"] = "******"
        projected_rows.append([_to_display_value(record[name]) for name in column_names])

    return {"columns": column_names, "rows": projected_rows}
