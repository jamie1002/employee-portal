"""≒ Node 版 src/app.js + src/server.js（FastAPI app 組裝與 lifespan）。"""
from contextlib import asynccontextmanager

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import Response

from app.config.db import close_pool, init_pool
from app.config.settings import settings
from app.jobs.absent_auto_mark import run_absent_auto_mark_job
from app.jobs.demo_auto_reset import (
    check_idle_and_reset_job,
    is_enabled as demo_reset_enabled,
    mark_activity,
    run_reset as run_demo_reset,
)
from app.middleware.errors import register_exception_handlers
from app.middleware.security_headers import SecurityHeadersMiddleware
from app.routers import (
    admin_schema,
    attendance,
    auth,
    demo,
    department,
    export,
    health,
    holiday,
    leave_quota,
    leave_request,
    overtime_request,
    punch_request,
    room,
    room_booking,
    settings as settings_router,
    user,
)
from app.utils.clock import reset_request_scoped_cache
from app.utils.json_response import CustomJSONResponse, patch_datetime_encoding
from app.utils.logger import logger

patch_datetime_encoding()

_scheduler: AsyncIOScheduler | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _scheduler
    await init_pool()

    _scheduler = AsyncIOScheduler()
    # 曠職自動標記不分環境都要跑（本機開發也需要看到效果），伺服器啟動先跑一次、之後每 6 小時一次
    # （IntervalTrigger 預設從「現在 + interval」開始排下一次，故這裡先手動跑一次涵蓋啟動當下）。
    _scheduler.add_job(run_absent_auto_mark_job, "interval", seconds=6 * 60 * 60)
    await run_absent_auto_mark_job()

    if demo_reset_enabled():
        idle_threshold_seconds = settings.DEMO_RESET_IDLE_MINUTES * 60
        check_interval_seconds = min(idle_threshold_seconds, 5 * 60)
        _scheduler.add_job(check_idle_and_reset_job, "interval", seconds=check_interval_seconds)
        # 每次程序啟動（含雲端平台閒置休眠後被下一位訪客喚醒的冷啟動）都先重置一次。
        await run_demo_reset()

    _scheduler.start()
    logger.info(f"後端伺服器已啟動（環境：{settings.NODE_ENV}）")

    yield

    _scheduler.shutdown(wait=False)
    await close_pool()


app = FastAPI(lifespan=lifespan, default_response_class=CustomJSONResponse)

_allowed_origins = [o.strip() for o in (settings.CORS_ORIGINS or "http://localhost:5173").split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(SecurityHeadersMiddleware)

register_exception_handlers(app)


@app.middleware("http")
async def _track_activity(request: Request, call_next):
    # 排除 /api/health：雲端平台會定期打健康檢查，若計入活動時間，展示資料的閒置重置永遠不會觸發。
    if request.url.path != "/api/health":
        mark_activity()
    # 每個請求開始時清空虛擬時鐘的請求範圍快取（見 utils/clock.py），確保這是「新的一次」計算。
    reset_request_scoped_cache()
    return await call_next(request)


app.include_router(health.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(attendance.router, prefix="/api")
app.include_router(settings_router.router, prefix="/api")
app.include_router(punch_request.router, prefix="/api")
app.include_router(leave_request.router, prefix="/api")
app.include_router(overtime_request.router, prefix="/api")
app.include_router(room.router, prefix="/api")
app.include_router(room_booking.router, prefix="/api")
app.include_router(user.router, prefix="/api")
app.include_router(department.router, prefix="/api")
app.include_router(demo.router, prefix="/api")
app.include_router(export.router, prefix="/api")
app.include_router(holiday.router, prefix="/api")
app.include_router(leave_quota.router, prefix="/api")
app.include_router(admin_schema.router, prefix="/api")
