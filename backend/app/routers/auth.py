"""≒ Node 版 routes/auth.routes.js + controllers/auth.controller.js。"""
from fastapi import APIRouter, Body, Depends

from app.middleware.auth import get_current_user
from app.schemas.auth import parse_change_password, parse_login
from app.services import auth as auth_service

router = APIRouter()


@router.post("/auth/login", status_code=200)
async def login(payload: dict = Body(default={})):
    data = parse_login(payload)
    result = await auth_service.login(data["email"], data["password"])
    return {"token": result["token"], "user": result["user"]}


@router.get("/auth/me", status_code=200)
async def get_me(current_user: dict = Depends(get_current_user)):
    user = await auth_service.get_current_user(current_user["id"])
    return {"user": user}


@router.post("/auth/change-password", status_code=200)
async def change_password(payload: dict = Body(default={}), current_user: dict = Depends(get_current_user)):
    data = parse_change_password(payload)
    user = await auth_service.change_password(current_user["id"], data["old_password"], data["new_password"])
    return {"user": user}
