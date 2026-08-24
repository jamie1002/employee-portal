"""批次三 #19：展示用可調虛擬時鐘。後端唯一合法取得「現在時間」的入口。

一個儲存「設定當下的真實時間」（real_anchor）與「當時設定的虛擬時間」
（virtual_anchor）的單列設定表，兩者差即為 offset：get_virtual_now() = 真實現在 + offset，
並 clamp 在展示範圍內。全面覆蓋：打卡時間戳、補打卡/請假/加班申請的 created_at、審核的
reviewed_at、曠職自動標記排程判斷的「今天」、punch_date 推導，一律呼叫這裡，不得再呼叫
Python 內建的 datetime.now() 或依賴 PostgreSQL 欄位的 DEFAULT now()。
"""
from contextvars import ContextVar
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from app.config.db import query

_TAIPEI = ZoneInfo("Asia/Taipei")

# 同一次請求內多次呼叫 get_virtual_now() 應回傳同一個值，避免同一次打卡的 punch_date
# 與 punch_in_time 因兩次呼叫跨過秒界而不一致。用 ContextVar 而非在每個 service 函式
# 之間手動傳遞 now 參數，是為了不用把這個「非業務邏輯」的關注點滲透進整條呼叫鏈的
# 每一層函式簽名——FastAPI 的中介層在每個請求開始時重設這個快取（見 main.py）。
_request_scoped_now: ContextVar[datetime | None] = ContextVar("_request_scoped_now", default=None)


def reset_request_scoped_cache() -> None:
    """供 FastAPI middleware 在每個請求開始時呼叫，清空上一個請求殘留的快取值。"""
    _request_scoped_now.set(None)

CLAMP_MIN = datetime(2026, 8, 24, 0, 0, tzinfo=_TAIPEI).astimezone(timezone.utc)
CLAMP_MAX = datetime(2026, 8, 31, 23, 59, 59, 999999, tzinfo=_TAIPEI).astimezone(timezone.utc)
DEFAULT_VIRTUAL = datetime(2026, 8, 24, 9, 0, tzinfo=_TAIPEI).astimezone(timezone.utc)


async def _get_offset(conn=None) -> tuple[datetime, datetime]:
    text = "SELECT real_anchor, virtual_anchor FROM demo_clock WHERE id = 1"
    rows = await (conn.fetch(text) if conn is not None else query(text))
    if not rows:
        # 種子資料理論上一定會建立這一列；萬一資料庫尚未跑過 seed，退回預設值而非炸掉。
        return datetime.now(timezone.utc), DEFAULT_VIRTUAL
    row = rows[0]
    return row["real_anchor"], row["virtual_anchor"]


def _clamp(moment: datetime) -> datetime:
    if moment < CLAMP_MIN:
        return CLAMP_MIN
    if moment > CLAMP_MAX:
        return CLAMP_MAX
    return moment


async def get_virtual_now(conn=None) -> datetime:
    """回傳 real_now() + offset，並 clamp 在 2026-08-24 00:00 ~ 2026-08-31 23:59:59.999999
    （Asia/Taipei）範圍內；超過上限固定在上限值，不會繼續往後跑到範圍外。

    同一次請求內的第一次呼叫會把結果快取起來，之後在同一請求內再呼叫直接回傳快取值
    （見上方 _request_scoped_now 的說明）。
    """
    cached = _request_scoped_now.get()
    if cached is not None:
        return cached

    real_anchor, virtual_anchor = await _get_offset(conn=conn)
    offset = virtual_anchor - real_anchor
    result = _clamp(datetime.now(timezone.utc) + offset)
    _request_scoped_now.set(result)
    return result


async def set_virtual_now(new_virtual_now: datetime, conn=None) -> None:
    """設定新的虛擬時間基準點：以「現在」為 real_anchor、new_virtual_now（clamp 後）為
    virtual_anchor，換算出新的 offset。供 PUT /api/demo/clock 使用。

    撥動時間後必須清掉請求快取，否則同一次請求（或同一個測試函式，兩者共用同一個
    ContextVar 作用範圍）內若先呼叫過 get_virtual_now() 再呼叫這裡，之後同一範圍內
    再呼叫 get_virtual_now() 會拿到撥動前的舊快取值，而非真正生效的新時間。
    """
    clamped = _clamp(new_virtual_now)
    real_now = datetime.now(timezone.utc)
    text = """UPDATE demo_clock SET real_anchor = $1, virtual_anchor = $2, updated_at = now() WHERE id = 1"""
    if conn is not None:
        await conn.execute(text, real_now, clamped)
    else:
        await query(text, real_now, clamped)
    reset_request_scoped_cache()


async def reset_virtual_clock(conn=None) -> None:
    """重置回預設值 2026-08-24 09:00（Asia/Taipei）。供展示資料重置流程呼叫。"""
    await set_virtual_now(DEFAULT_VIRTUAL, conn=conn)
