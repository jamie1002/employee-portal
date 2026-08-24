"""自訂 JSON 序列化：datetime 輸出格式須與 Node 版 `Date.toISOString()` 完全一致
（`YYYY-MM-DDTHH:mm:ss.sssZ`），前端 date-fns 直接吃這個字串，格式不同會顯示壞掉。

FastAPI 即使沒有宣告 response_model，仍會在 render() 之前先跑一次 jsonable_encoder()
（見 fastapi.routing 的 serialize_response()），所以光靠自訂 Response.render() 的
json.dumps(default=...) 攔截不到 datetime——輪到 render() 時它早就被 jsonable_encoder
轉成字串了。因此改在 FastAPI 內建的 ENCODERS_BY_TYPE 對照表動手，這是官方公開、
供使用者覆寫特定型別編碼方式的介面。
"""
import datetime as dt
import decimal
import json

from fastapi.encoders import ENCODERS_BY_TYPE
from fastapi.responses import JSONResponse


def _encode_datetime(value: dt.datetime) -> str:
    value = value.astimezone(dt.timezone.utc)
    return value.strftime("%Y-%m-%dT%H:%M:%S.") + f"{value.microsecond // 1000:03d}Z"


def patch_datetime_encoding() -> None:
    ENCODERS_BY_TYPE[dt.datetime] = _encode_datetime
    ENCODERS_BY_TYPE[decimal.Decimal] = float


class CustomJSONResponse(JSONResponse):
    """保留作為第二層防護（例如直接建構 Response 而繞過 jsonable_encoder 的情境）。"""

    def render(self, content) -> bytes:
        return json.dumps(
            content,
            ensure_ascii=False,
            default=lambda v: _encode_datetime(v) if isinstance(v, dt.datetime) else str(v),
            separators=(",", ":"),
        ).encode("utf-8")
