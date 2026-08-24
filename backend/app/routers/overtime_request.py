"""≒ Node 版 routes/overtimeRequest.routes.js + controllers/overtimeRequest.controller.js。"""
from fastapi import APIRouter, Body, Depends, Request

from app.middleware.auth import get_current_user, require_roles
from app.schemas.request import parse_create_overtime_request, parse_request_query
from app.services import overtime_request as overtime_request_service
from app.services import request_review as request_review_service
from app.utils.app_error import AppError

router = APIRouter()
TABLE = "overtime_requests"


@router.post("/overtime-requests", status_code=201)
async def create(payload: dict = Body(default={}), current_user: dict = Depends(get_current_user)):
    data = parse_create_overtime_request(payload)
    request = await overtime_request_service.create(
        current_user["id"], data["start_time"], data["end_time"], data["reason"]
    )
    return {"request": request}


@router.get("/overtime-requests/me", status_code=200)
async def get_my_requests(request: Request, current_user: dict = Depends(get_current_user)):
    parsed = parse_request_query(dict(request.query_params))
    requests = await overtime_request_service.get_my_requests(current_user["id"], parsed["status"])
    return {"requests": requests}


@router.get("/overtime-requests/pending", status_code=200)
async def get_pending(current_user: dict = Depends(require_roles("manager", "admin"))):
    requests = await overtime_request_service.get_pending(current_user)
    return {"requests": requests}


@router.patch("/overtime-requests/{request_id}/review", status_code=200)
async def review(
    request_id: str, payload: dict = Body(default={}), current_user: dict = Depends(require_roles("manager", "admin"))
):
    try:
        parsed_id = int(request_id)
    except ValueError:
        raise AppError(404, "找不到該申請單", "NOT_FOUND") from None

    request = await request_review_service.review_request(
        table=TABLE,
        request_id=parsed_id,
        action=payload.get("action"),
        review_note=payload.get("review_note"),
        reviewer=current_user,
    )
    return {"request": request}
