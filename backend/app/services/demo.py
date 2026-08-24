"""≒ Node 版 services/demo.service.js。"""
from app.config.business_tables import BUSINESS_TABLES
from app.config.db import with_transaction
from app.services import demo_seed


async def _truncate_business_tables(conn) -> None:
    await conn.execute(f"TRUNCATE TABLE {', '.join(BUSINESS_TABLES)} RESTART IDENTITY CASCADE")


async def _collect_counts(conn) -> dict:
    counts = {}
    for table in BUSINESS_TABLES:
        row = await conn.fetchrow(f"SELECT COUNT(*) FROM {table}")
        counts[table] = int(row["count"])
    return counts


async def reset_demo_data() -> dict:
    """於單一交易內清空全部業務資料表並重新載入種子資料。TRUNCATE 後 seed 失敗會留下
    沒有任何帳號的空資料庫，因此交易保護是必要的而非可選的。
    """
    async with with_transaction() as conn:
        await _truncate_business_tables(conn)
        await demo_seed.run_seed(conn)
        return await _collect_counts(conn)
