"""asyncpg 連線池與查詢輔助（≒ Node 版 config/db.js）。維持無 ORM 風格，手寫 SQL。"""
import re
import ssl
from contextlib import asynccontextmanager

import asyncpg

from app.config.settings import settings

_LOCAL_HOST_PATTERN = re.compile(r"localhost|127\.0\.0\.1|@postgres[:/]")

_pool: asyncpg.Pool | None = None


def resolve_connection_string() -> str:
    """NODE_ENV=test 時必須使用 TEST_DATABASE_URL，避免測試打到開發資料庫。"""
    if settings.NODE_ENV == "test":
        if not settings.TEST_DATABASE_URL:
            raise RuntimeError("錯誤：NODE_ENV=test 時必須設定 TEST_DATABASE_URL。")
        return settings.TEST_DATABASE_URL
    return settings.DATABASE_URL


def resolve_ssl(connection_string: str):
    """本機／Docker 內部連線不啟用 SSL；其餘（如 Neon）啟用且不驗證憑證鏈。"""
    if _LOCAL_HOST_PATTERN.search(connection_string):
        return None
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context


async def init_connection(conn: asyncpg.Connection) -> None:
    # 對齊 Node 版 `pg` 驅動的預設行為：NUMERIC 一律以字串傳遞（不轉 float/Decimal），
    # 保留 NUMERIC(5,2) 宣告的小數位數（如 "8.00"）。前端與既有測試都是照這個字串格式比對
    # （例如 work_hours 斷言為 '8.00' 而非數字 8），轉成 float 會讓小數位數與型別都對不上。
    await conn.set_type_codec(
        "numeric",
        encoder=str,
        decoder=str,
        schema="pg_catalog",
        format="text",
    )


async def init_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        connection_string = resolve_connection_string()
        _pool = await asyncpg.create_pool(
            dsn=connection_string,
            ssl=resolve_ssl(connection_string),
            init=init_connection,
        )
    return _pool


async def close_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


def get_pool() -> asyncpg.Pool:
    if _pool is None:
        raise RuntimeError("資料庫連線池尚未初始化")
    return _pool


async def query(text: str, *params):
    pool = get_pool()
    async with pool.acquire() as conn:
        return await conn.fetch(text, *params)


def parse_row_count(status_tag: str) -> int:
    """asyncpg execute() 回傳如 'DELETE 1'／'UPDATE 0' 的狀態字串，取出影響列數。"""
    return int(status_tag.rsplit(" ", 1)[-1])


async def execute(text: str, *params) -> int:
    """執行不需要 RETURNING 結果集的語句（如 DELETE），回傳影響列數。"""
    pool = get_pool()
    async with pool.acquire() as conn:
        status = await conn.execute(text, *params)
        return parse_row_count(status)


@asynccontextmanager
async def with_transaction():
    """在單一交易內執行一連串操作，任一步驟失敗則整體回滾。

    交易內所有查詢必須使用 yield 出來的 conn，不可混用 query()，
    否則那些查詢會在交易之外執行，回滾時不會被撤銷。
    """
    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.transaction():
            yield conn
