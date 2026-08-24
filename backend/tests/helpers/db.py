"""≒ Node 版 backend/tests/helpers/db.js。"""
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse

import asyncpg

from app.config.db import init_connection, resolve_ssl
from app.config.settings import settings
from app.db_scripts.backfill_history import run_backfill
from app.services.demo_seed import build_seed_sql

_MIGRATIONS_DIR = Path(__file__).resolve().parents[3] / "db" / "migrations"

TEST_DATABASE_URL = settings.TEST_DATABASE_URL


def _assert_is_test_database(connection_string: str | None) -> None:
    if not connection_string:
        raise RuntimeError("錯誤：未設定 TEST_DATABASE_URL，測試中止。請確認 .env 已設定測試專用資料庫連線字串。")

    db_name = urlparse(connection_string).path.lstrip("/")
    if not db_name.endswith("_test"):
        raise RuntimeError(
            f"錯誤：TEST_DATABASE_URL 指向的資料庫名稱「{db_name}」不以 _test 結尾，"
            "為避免誤清空開發資料庫，測試在執行任何清空動作之前已中止。"
        )


# 模組載入時立即檢查，確保任何清空動作發生前這道防線已經生效。
_assert_is_test_database(TEST_DATABASE_URL)

_test_pool: asyncpg.Pool | None = None
_migrated = False
_cached_seed_sql: str | None = None


async def _get_test_pool() -> asyncpg.Pool:
    global _test_pool
    if _test_pool is None:
        _test_pool = await asyncpg.create_pool(
            dsn=TEST_DATABASE_URL, ssl=resolve_ssl(TEST_DATABASE_URL), init=init_connection
        )
    return _test_pool


async def _ensure_migrated() -> None:
    global _migrated
    if _migrated:
        return
    pool = await _get_test_pool()
    files = sorted(p for p in _MIGRATIONS_DIR.iterdir() if p.suffix == ".sql")
    async with pool.acquire() as conn:
        for file in files:
            await conn.execute(file.read_text(encoding="utf-8"))
    _migrated = True


async def reset_database() -> None:
    """清空測試資料庫中的全部業務資料表並重新載入種子資料。
    供各測試於每個 test 呼叫，確保測試可任意順序執行且互不污染。
    """
    global _cached_seed_sql
    _assert_is_test_database(TEST_DATABASE_URL)
    await _ensure_migrated()

    if _cached_seed_sql is None:
        _cached_seed_sql = await build_seed_sql()

    pool = await _get_test_pool()
    async with pool.acquire() as conn:
        await conn.execute(_cached_seed_sql)
        # 與 demo_seed.run_seed() 同一套流程（見批次三 #20），只是這裡重用已快取的
        # seed SQL 字串而非每次測試都重新跑一次 bcrypt 雜湊，避免拖慢整個測試套件。
        await run_backfill(conn)


async def close_test_db() -> None:
    global _test_pool
    if _test_pool is not None:
        await _test_pool.close()
        _test_pool = None


@asynccontextmanager
async def raw_connection():
    """供測試直接下 SQL（如 Node 版 testPool.query()）：insert_attendance 之類的輔助情境。"""
    pool = await _get_test_pool()
    async with pool.acquire() as conn:
        yield conn
