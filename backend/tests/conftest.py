"""pytest 共用設定與 fixture（≒ Node 版 tests/setup.js + tests/helpers/db.js 的 fixture 部分）。

務必在匯入任何 app 模組之前先設定 NODE_ENV=test，確保 app.config.settings 載入時
resolve_connection_string() 會指向 TEST_DATABASE_URL，不會誤連開發資料庫。

連線池刻意採「每個測試各自建立、各自關閉」而非 session 共用：pytest-asyncio 在
asyncio_mode=auto 下每個測試函式預設各有自己的 event loop，asyncpg 連線跨 loop
使用會直接失敗（尤其 Windows ProactorEventLoop），function-scoped 生命週期最單純可靠。
"""
import os

os.environ["NODE_ENV"] = "test"

import pytest
from httpx import ASGITransport, AsyncClient

from app.config.db import close_pool, init_pool
from app.main import app
from tests.helpers.db import close_test_db, raw_connection, reset_database


@pytest.fixture
async def client():
    await init_pool()
    await reset_database()
    # raise_app_exceptions=False：讓未預期例外真正走過 errors.py 的 500 處理，
    # 回傳正常的 HTTP 500 回應，而不是把例外直接丟回測試程式碼（httpx 預設行為，
    # 對照 Node 版 supertest 打真正的 app 會得到 500 回應而非拋出例外）。
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    try:
        async with AsyncClient(transport=transport, base_url="http://testserver/api") as ac:
            yield ac
    finally:
        await close_pool()
        await close_test_db()


@pytest.fixture
async def db(client):
    """供測試直接下 SQL 驗證資料庫狀態（如 Node 版 testPool）。依賴 client fixture
    確保使用同一個測試的 event loop，且測試結束時由 client fixture 一併清理連線池。
    """
    async with raw_connection() as conn:
        yield conn
