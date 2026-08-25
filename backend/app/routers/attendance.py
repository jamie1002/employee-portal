"""≒ Node 版 routes/attendance.routes.js + controllers/attendance.controller.js。"""
from fastapi import APIRouter, Depends, Request

from app.middleware.auth import get_current_user, require_roles
from app.schemas.attendance import (
    parse_attendance_changes_query,
    parse_company_attendance_query,
    parse_my_attendance_query,
)
from app.services import attendance as attendance_service
from app.services import attendance_changes as attendance_changes_service

router = APIRouter()


# 打卡對象一律取自 token（current_user["id"]），故意不解析請求主體中的任何 user_id。
@router.post("/attendance/punch-in", status_code=201)
async def punch_in(current_user: dict = Depends(get_current_user)):
    attendance = await attendance_service.punch_in(current_user["id"])
    return {"attendance": attendance}


@router.post("/attendance/punch-out", status_code=200)
async def punch_out(current_user: dict = Depends(get_current_user)):
    attendance = await attendance_service.punch_out(current_user["id"])
    return {"attendance": attendance}


@router.get("/attendance/today", status_code=200)
async def get_today(current_user: dict = Depends(get_current_user)):
    attendance = await attendance_service.get_today(current_user["id"])
    return {"attendance": attendance}


# v1.6：晚下班提示彈窗選擇「算作處理私人事務」時呼叫，無請求主體——固定文字由
# 伺服器端寫死（見 attendance_service.mark_today_note()），不接受前端傳入內容。
@router.post("/attendance/today/note", status_code=200)
async def mark_today_note(current_user: dict = Depends(get_current_user)):
    attendance = await attendance_service.mark_today_note(current_user["id"])
    return {"attendance": attendance}


# 查詢對象一律取自 token，故意不解析 query 中的任何 user_id。
@router.get("/attendance/me", status_code=200)
async def get_my_records(request: Request, current_user: dict = Depends(get_current_user)):
    parsed = parse_my_attendance_query(dict(request.query_params))
    result = await attendance_service.get_my_records(
        current_user["id"],
        start_date=parsed["start_date"],
        end_date=parsed["end_date"],
        status=parsed["status"],
        page=parsed["page"],
        page_size=parsed["page_size"],
    )
    return {
        "records": result["records"],
        "total": result["total"],
        "page": result["page"],
        "page_size": result["page_size"],
    }


@router.get("/attendance", status_code=200)
async def get_all(request: Request, current_user: dict = Depends(require_roles("admin"))):
    parsed = parse_company_attendance_query(dict(request.query_params))
    records = await attendance_service.get_all(
        user_id=parsed["user_id"], department_id=parsed["department_id"],
        start_date=parsed["start_date"], end_date=parsed["end_date"], status=parsed["status"],
    )
    return {"records": records}


# 出勤異動顯示（批次三 #18）：本人一律可查自己；admin 全公司；manager 限同部門
# （權限判斷集中在 attendance_changes_service，這裡不用 require_roles 卡角色）。
@router.get("/attendance/changes", status_code=200)
async def get_changes(request: Request, current_user: dict = Depends(get_current_user)):
    parsed = parse_attendance_changes_query(dict(request.query_params))
    changes = await attendance_changes_service.get_changes(
        current_user, parsed["user_id"], parsed["department_id"], parsed["start_date"], parsed["end_date"]
    )
    return {"changes": changes}
