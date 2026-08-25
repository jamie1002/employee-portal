"""批次三 #17：GET /api/admin/schema，admin 專屬、唯讀。
v1.4 需求六.1：新增 GET /api/admin/schema/{table}/rows，資料內容預覽。
"""
from fastapi import APIRouter, Depends

from app.middleware.auth import require_roles
from app.services.schema_info import get_schema_overview, get_table_preview

router = APIRouter()


@router.get("/admin/schema", status_code=200)
async def get_schema(current_user: dict = Depends(require_roles("admin"))):
    overview = await get_schema_overview()
    return overview


@router.get("/admin/schema/{table}/rows", status_code=200)
async def get_schema_table_rows(table: str, current_user: dict = Depends(require_roles("admin"))):
    return await get_table_preview(table)
