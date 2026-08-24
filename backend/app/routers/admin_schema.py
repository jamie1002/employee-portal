"""批次三 #17：GET /api/admin/schema，admin 專屬、唯讀。"""
from fastapi import APIRouter, Depends

from app.middleware.auth import require_roles
from app.services.schema_info import get_schema_overview

router = APIRouter()


@router.get("/admin/schema", status_code=200)
async def get_schema(current_user: dict = Depends(require_roles("admin"))):
    overview = await get_schema_overview()
    return overview
