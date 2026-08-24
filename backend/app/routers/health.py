"""≒ Node 版 routes/health.routes.js。"""
from datetime import datetime, timezone

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.config.db import get_pool

router = APIRouter()


@router.get("/health")
async def health():
    try:
        pool = get_pool()
        async with pool.acquire() as conn:
            await conn.fetchval("SELECT 1")
        return {
            "status": "ok",
            "database": "connected",
            "serverTime": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        }
    except Exception:  # noqa: BLE001
        return JSONResponse(
            status_code=503,
            content={"status": "error", "database": "unavailable", "message": "資料庫目前無法連線。"},
        )
