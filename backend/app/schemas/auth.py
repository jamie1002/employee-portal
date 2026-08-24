"""≒ Node 版 validators/auth.schema.js。"""
import re

from app.schemas.common import require_str, validation_error

# 前端顯示文字必須與此完全一致，兩處不同步會讓使用者收到矛盾提示。
PASSWORD_RULE_MESSAGE = "新密碼至少需 8 碼，且需同時包含英文字母與數字"


def _validate_password_rule(value: str) -> str:
    if len(value) < 8 or not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
        raise validation_error(PASSWORD_RULE_MESSAGE)
    return value


def parse_login(data: dict) -> dict:
    email = require_str(data, "email", "缺少必填欄位：email")
    password = require_str(data, "password", "缺少必填欄位：password")
    return {"email": email, "password": password}


def parse_change_password(data: dict) -> dict:
    old_password = require_str(data, "oldPassword", "缺少必填欄位：oldPassword")
    new_password_raw = data.get("newPassword")
    if not isinstance(new_password_raw, str) or len(new_password_raw) < 8:
        raise validation_error(PASSWORD_RULE_MESSAGE)
    new_password = _validate_password_rule(new_password_raw)
    return {"old_password": old_password, "new_password": new_password}
