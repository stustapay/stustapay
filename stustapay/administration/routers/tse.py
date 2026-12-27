from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from stustapay.core.http.auth_user import CurrentAuthToken
from stustapay.core.http.context import ContextTseService
from stustapay.core.schema.tse import NewTse, Tse, TseExportState, UpdateTse

router = APIRouter(
    prefix="/tses",
    tags=["tses"],
    responses={404: {"description": "Not found"}},
)


@router.get("/", response_model=list[Tse])
async def list_tses(token: CurrentAuthToken, tse_service: ContextTseService, node_id: int):
    return await tse_service.list_tses(token=token, node_id=node_id)


@router.post("/", response_model=Tse)
async def create_tse(token: CurrentAuthToken, tse_service: ContextTseService, new_tse: NewTse, node_id: int):
    return await tse_service.create_tse(token=token, new_tse=new_tse, node_id=node_id)


@router.get("/unsynced", response_model=list[Tse])
async def list_unsynced_tses(token: CurrentAuthToken, tse_service: ContextTseService, node_id: int):
    return await tse_service.list_unsynced_tses(token=token, node_id=node_id)


@router.post("/{tse_id}", response_model=Tse)
async def update_tse(
    token: CurrentAuthToken,
    tse_service: ContextTseService,
    tse_id: int,
    updated_tse: UpdateTse,
    node_id: int,
):
    return await tse_service.update_tse(token=token, tse_id=tse_id, updated_tse=updated_tse, node_id=node_id)


@router.get("/{tse_id}/export", response_model=TseExportState)
async def get_tse_export_state(token: CurrentAuthToken, tse_service: ContextTseService, tse_id: int, node_id: int):
    return await tse_service.get_tse_export_state(token=token, tse_id=tse_id, node_id=node_id)


@router.post("/{tse_id}/export", response_model=TseExportState)
async def request_tse_export(
    token: CurrentAuthToken, tse_service: ContextTseService, tse_id: int, node_id: int, is_full: bool = False
):
    return await tse_service.request_tse_export(token=token, tse_id=tse_id, node_id=node_id, is_full=is_full)


@router.delete("/{tse_id}/export", response_model=TseExportState)
async def cancel_tse_export(token: CurrentAuthToken, tse_service: ContextTseService, tse_id: int, node_id: int):
    return await tse_service.cancel_tse_export(token=token, tse_id=tse_id, node_id=node_id)


@router.get(
    "/{tse_id}/export/download",
    responses={
        "200": {
            "description": "Successful Response",
            "content": {"application/x-tar": {}},
        }
    },
)
async def download_tse_export(token: CurrentAuthToken, tse_service: ContextTseService, tse_id: int, node_id: int):
    download = await tse_service.get_tse_export_download(token=token, tse_id=tse_id, node_id=node_id)
    headers = {
        "Content-Disposition": f'attachment; filename="{download.filename}"',
        "Content-Length": str(download.size),
    }
    return StreamingResponse(download.content, headers=headers, media_type="application/x-tar")
