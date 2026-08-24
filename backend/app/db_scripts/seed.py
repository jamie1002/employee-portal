"""≒ Node 版 db/scripts/seed.js。"""
import asyncio
import sys

import asyncpg

from app.config.db import resolve_ssl
from app.config.settings import settings
from app.services import demo_seed


async def run_seed(connection_string: str | None) -> None:
    if not connection_string:
        print("錯誤：未設定 DATABASE_URL，無法執行種子腳本。")
        sys.exit(1)

    conn = await asyncpg.connect(dsn=connection_string, ssl=resolve_ssl(connection_string))
    print("開始執行種子資料...")
    # 呼叫 demo_seed.run_seed() 而非自己重新組一次 conn.execute(sql)，確保這支獨立 CLI
    # 腳本（本機 `npm run db:seed`、CI 初始化）跟 demo 重置 API 走同一套流程，兩邊都會
    # 套用批次三 #20 的歷史回填——否則歷史回填只會在 POST /api/demo/reset 時發生，
    # 本機開發與 CI 種下的資料反而少一段，這正是先前 tests/helpers/db.py 曾發生過的
    # 同一種流程分岔問題。
    await demo_seed.run_seed(conn)
    print("種子資料寫入完成：三組展示帳號、部門、系統設定、場地、示範資料與歷史回填。")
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
