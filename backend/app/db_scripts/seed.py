"""≒ Node 版 db/scripts/seed.js。"""
import asyncio
import sys

import asyncpg

from app.config.db import resolve_ssl
from app.config.settings import settings
from app.services.demo_seed import build_seed_sql


async def run_seed(connection_string: str | None) -> None:
    if not connection_string:
        print("錯誤：未設定 DATABASE_URL，無法執行種子腳本。")
        sys.exit(1)

    sql = await build_seed_sql()

    conn = await asyncpg.connect(dsn=connection_string, ssl=resolve_ssl(connection_string))
    print("開始執行種子資料...")
    await conn.execute(sql)
    print("種子資料寫入完成：三組展示帳號、部門、系統設定、場地與示範資料。")
    await conn.close()


def main() -> None:
    target = settings.TEST_DATABASE_URL if "--test" in sys.argv else settings.DATABASE_URL
    try:
        asyncio.run(run_seed(target))
    except Exception as err:  # noqa: BLE001
        print(f"種子腳本執行失敗：{err}")
        sys.exit(1)


if __name__ == "__main__":
    main()
