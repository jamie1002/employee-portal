"""JWT 簽發與驗證（≒ Node 版 utils/jwt.js）。"""
import re
from datetime import datetime, timedelta, timezone

import jwt as pyjwt

from app.config.settings import settings

_DURATION_PATTERN = re.compile(r"^(\d+)\s*(s|m|h|d)$", re.IGNORECASE)
_UNIT_SECONDS = {"s": 1, "m": 60, "h": 3600, "d": 86400}


def _parse_expires_in(expires_in: str) -> timedelta:
    match = _DURATION_PATTERN.match(expires_in.strip())
    if not match:
        raise ValueError(f"無法解析的 JWT_EXPIRES_IN 格式：{expires_in}")
    amount, unit = match.groups()
    return timedelta(seconds=int(amount) * _UNIT_SECONDS[unit.lower()])


def sign_token(payload: dict) -> str:
    """簽發 JWT。payload 僅應包含 { id, role, department_id }。"""
    to_encode = dict(payload)
    now = datetime.now(timezone.utc)
    to_encode["iat"] = int(now.timestamp())
    to_encode["exp"] = int((now + _parse_expires_in(settings.JWT_EXPIRES_IN)).timestamp())
    return pyjwt.encode(to_encode, settings.JWT_SECRET, algorithm="HS256")


def verify_token(token: str) -> dict:
    """驗證並解碼 JWT，簽章不符或已過期皆會拋出例外。
    PyJWT 預設會額外驗證 iat 不得晚於目前時間，但 Node 版 jsonwebtoken 沒有這條規則
    （僅驗證 exp），關掉以維持與 Node 版一致的驗證強度——否則展示用虛擬時鐘把「現在」
    往回調時，登入時簽發的 token 會被誤判為「尚未生效」。
    """
    return pyjwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"], options={"verify_iat": False})
