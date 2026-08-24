"""批次三 #21：匯出模組路由。預設回傳 JSON 預覽；?format=xlsx 回傳檔案下載。"""
from fastapi import APIRouter, Body, Depends, Request
from starlette.responses import Response

from app.middleware.auth import require_roles
from app.schemas.export import parse_export_kind, parse_export_request
from app.services import export as export_service

router = APIRouter()


@router.post("/exports/{kind}", status_code=200)
async def export_data(
    kind: str,
    request: Request,
    payload: dict = Body(default={}),
    current_user: dict = Depends(require_roles("admin", "manager")),
):
    parsed_kind = parse_export_kind(kind)
    parsed = parse_export_request(parsed_kind, payload)

    if request.query_params.get("format") == "xlsx":
        content = await export_service.build_export_xlsx(
            parsed_kind, parsed["columns"], parsed["filters"], current_user
        )
        filename = f"{parsed_kind}.xlsx"
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    preview = await export_service.get_export_preview(
        parsed_kind, parsed["columns"], parsed["filters"], current_user
    )
    return preview
