"""≒ Node 版 routes/leaveRequest.routes.js + controllers/leaveRequest.controller.js。"""
from fastapi import APIRouter, Body, Depends, Request

from app.middleware.auth import get_current_user, require_roles
from app.schemas.request import parse_create_leave_request, parse_request_query
from app.services import leave_request as leave_request_service
from app.services import request_review as request_review_service
from app.utils.app_error import AppError

router = APIRouter()
TABLE = "leave_requests"


@router.post("/leave-requests", status_code=201)
async def create(payload: dict = Body(default={}), current_user: dict = Depends(get_current_user)):
    data = parse_create_leave_request(payload)
    request = await leave_request_service.create(
        current_user["id"], data["leave_type"], data["start_time"], data["end_time"], data["reason"]
    )
    return {"request": request}


@router.get("/leave-requests/me", status_code=200)
async def get_my_requests(request: Request, current_user: dict = Depends(get_current_user)):
    parsed = parse_request_query(dict(request.query_params))
    requests = await leave_request_service.get_my_requests(current_user["id"], parsed["status"])
    return {"requests": requests}


@router.get("/leave-requests/pending", status_code=200)
async def get_pending(current_user: dict = Depends(require_roles("manager", "admin"))):
    requests = await leave_request_service.get_pending(current_user)
    return {"requests": requests}


@router.patch("/leave-requests/{request_id}/review", status_code=200)
async def review(
    request_id: str, payload: dict = Body(default={}), current_user: dict = Depends(require_roles("manager", "admin"))
):
    try:
        parsed_id = int(request_id)
    except ValueError:
        raise AppError(404, "找不到該申請單", "NOT_FOUND") from None

    # v1.5：核准不再覆寫 attendances（見 README「出勤資料純衍生」技術決策），
    # 審核流程純粹是申請單本身的狀態機，不再需要 on_approve 回呼。
    request = await request_review_service.review_request(
        table=TABLE,
        request_id=parsed_id,
        action=payload.get("action"),
        review_note=payload.get("review_note"),
        reviewer=current_user,
    )
    return {"request": request}
