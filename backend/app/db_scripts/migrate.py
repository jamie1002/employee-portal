"""≒ Node 版 db/scripts/migrate.js。"""
import asyncio
import sys
from pathlib import Path

import asyncpg

from app.config.db import resolve_ssl
from app.config.settings import settings

_MIGRATIONS_DIR = Path(__file__).resolve().parents[3] / "db" / "migrations"


async def run_migrations(connection_string: str | None) -> None:
    if not connection_string:
        print("錯誤：未設定 DATABASE_URL，無法執行遷移。")
        sys.exit(1)

    conn = await asyncpg.connect(dsn=connection_string, ssl=resolve_ssl(connection_string))

    files = sorted(p for p in _MIGRATIONS_DIR.iterdir() if p.suffix == ".sql")

    print(f"開始執行遷移，共 {len(files)} 個檔案...")
    for file in files:
        print(f"  執行中：{file.name}")
        await conn.execute(file.read_text(encoding="utf-8"))
        print(f"  完成：{file.name}")

    await conn.close()
    print("全部遷移執行完成。")


def main() -> None:
    target = settings.TEST_DATABASE_URL if "--test" in sys.argv else settings.DATABASE_URL
    try:
        asyncio.run(run_migrations(target))
    except Exception as err:  # noqa: BLE001
        print(f"遷移執行失敗：{err}")
        sys.exit(1)


if __name__ == "__main__":
    main()
