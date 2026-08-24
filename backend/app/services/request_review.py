"""三種申請單共用的審核狀態機（≒ Node 版 services/requestReview.service.js）。

個別申請類型僅透過 on_approve(conn, request) 回呼注入核准後的副作用（目前僅補打卡有），
通用邏輯對申請類型保持無知。整段流程包在單一交易內，任一步驟失敗都會讓申請單狀態一併回滾。
"""
from typing import Awaitable, Callable

from app.config.db import with_transaction
from app.repositories import request as request_repository
from app.utils.app_error import AppError
from app.utils.clock import get_virtual_now


async def review_request(
    table: str,
    request_id: int,
    action: str,
    review_note: str | None,
    reviewer: dict,
    on_approve: Callable[..., Awaitable] | None = None,
) -> dict:
    if action not in ("approve", "reject"):
        raise AppError(400, "審核動作僅接受 approve 或 reject", "VALIDATION_ERROR")
    if action == "reject" and not (review_note and review_note.strip()):
        raise AppError(400, "駁回時必須填寫審核備註", "VALIDATION_ERROR")

    async with with_transaction() as conn:
        request = await request_repository.find_by_id(table, request_id, conn=conn)
        if not request:
            raise AppError(404, "找不到該申請單", "NOT_FOUND")
        if request["status"] != "pending":
            raise AppError(409, "該申請單已被審核，無法重複審核", "ALREADY_REVIEWED")
        # 唯一管理者（admin）沒有代理人可以審核自己送出的申請，故豁免自審限制。
        if request["user_id"] == reviewer["id"] and reviewer["role"] != "admin":
            raise AppError(403, "不得審核自己送出的申請", "FORBIDDEN")
        if reviewer["role"] == "manager" and request["applicant_department_id"] != reviewer["department_id"]:
            raise AppError(403, "僅能審核所屬部門成員的申請", "FORBIDDEN")

        status = "approved" if action == "approve" else "rejected"
        reviewed_at = await get_virtual_now(conn=conn)
        updated = await request_repository.update_review(
            table, request_id, status, reviewer["id"], (review_note or "").strip() or None, reviewed_at, conn=conn
        )

        if action == "approve" and on_approve:
            await on_approve(conn, updated)

        return updated
