"""≒ Node 版 routes/demo.routes.js + controllers/demo.controller.js。"""
from fastapi import APIRouter, Depends

from app.middleware.auth import require_roles
from app.services import demo as demo_service

router = APIRouter()


@router.post("/demo/reset", status_code=200)
async def reset(current_user: dict = Depends(require_roles("admin"))):
    counts = await demo_service.reset_demo_data()
    return {"counts": counts}
