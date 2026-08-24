"""≒ Node 版 jobs/demoAutoReset.js。

公開展示環境只有一份共用資料庫：任一訪客若能把展示帳號密碼改掉，會直接影響之後所有訪客
能否用 README 公告的預設密碼登入（密碼已在 auth service 鎖死不可變更），但訪客仍可能弄亂
其他業務資料，因此正式環境仍需要定期自動重置。採「閒置才重置」而非固定時間間隔，避免剛好
在某位訪客操作到一半時把畫面資料清空——每次有 API 請求進來就更新 last_activity_at，只有連續
閒置超過門檻（代表這段時間沒有真人在用）才觸發重置，絕不會打斷正在使用中的人。
"""
import time

from app.config.settings import settings
from app.services.demo import reset_demo_data
from app.utils.logger import logger

CHECK_INTERVAL_SECONDS = 5 * 60

# 刻意使用真實時間（time.monotonic()）而非虛擬時鐘（見批次三 #19 app/utils/clock.py）：
# 這裡量的是「距離上一個真人動作過了多少真實時間」，虛擬時鐘一旦被訪客調到上限就會停在
# CLAMP_MAX 不再前進，若改用虛擬時間閒置判斷永遠不會超過門檻，重置機制會直接失效。
_last_activity_at = time.monotonic()


def mark_activity() -> None:
    global _last_activity_at
    _last_activity_at = time.monotonic()


def is_enabled() -> bool:
    return settings.NODE_ENV == "production" and settings.DEMO_RESET_IDLE_MINUTES != 0


async def run_reset() -> None:
    global _last_activity_at
    try:
        await reset_demo_data()
        logger.info(f"展示資料自動重置完成（閒置門檻 {settings.DEMO_RESET_IDLE_MINUTES} 分鐘）")
    except Exception as err:  # noqa: BLE001
        logger.error("展示資料自動重置失敗", err=str(err))
    finally:
        # 重置後刷新閒置基準點，避免下一輪檢查馬上又因「距上次重置已超過門檻」而重複觸發。
        mark_activity()


async def check_idle_and_reset_job() -> None:
    """供 APScheduler 呼叫：僅在連續閒置超過門檻時才觸發重置。"""
    idle_threshold_seconds = settings.DEMO_RESET_IDLE_MINUTES * 60
    idle_seconds = time.monotonic() - _last_activity_at
    if idle_seconds >= idle_threshold_seconds:
        await run_reset()
