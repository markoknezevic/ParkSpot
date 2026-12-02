"""Process parking rule chunks from an uploaded PDF."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, Response, UploadFile, status

from app.core.auth import require_registered_user
from app.parking_knowledge.services import ParkingKnowledgeService

router = APIRouter(
    prefix="/parking-knowledge",
    tags=["parking-knowledge"],
    dependencies=[Depends(require_registered_user)],
)


@router.post(
    "/documents/import",
    status_code=status.HTTP_201_CREATED,
    response_class=Response,
    responses={
        503: {"description": "Embedding model unavailable or inference failed"},
        413: {"description": "PDF upload exceeds the file size limit"},
        415: {"description": "Unsupported upload format"},
        422: {"description": "PDF could not be converted into parking rule chunks"},
    },
)
async def import_document(
    file: Annotated[UploadFile, File()],
    service: Annotated[ParkingKnowledgeService, Depends(ParkingKnowledgeService)],
) -> Response:
    """Process parking rule chunks from an uploaded PDF."""
    await service.chunk_parking_pdf(file.file)
    return Response(status_code=status.HTTP_201_CREATED)
