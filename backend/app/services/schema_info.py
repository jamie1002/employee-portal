"""批次三 #17：DB Schema 視覺化頁面。唯讀查詢 information_schema，僅回傳白名單內的表，
避免把 demo_clock 等內部物件暴露成系統設計。
"""
from app.config.business_tables import BUSINESS_TABLES
from app.config.db import query

# 與 BUSINESS_TABLES 共用同一份白名單：兩者定義的都是「這個應用程式的業務資料表」，
# demo_clock／序列等內部物件本就不該出現在任一份清單裡。
ALLOWED_TABLES = list(BUSINESS_TABLES)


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
