"""Index and retrieve general parking documentation."""

from collections.abc import Sequence
from typing import Annotated, BinaryIO

from fastapi import Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import ValidationError

from app.core.unit_of_work import UnitOfWork
from app.models import ParkingDocument
from app.parking_knowledge.embedding_client import EmbeddingClient
from app.parking_knowledge.repositories import ParkingKnowledgeRepository
from app.parking_knowledge.schemas import ParkingDocumentCreate, ParkingKnowledgeMatch, ParkingKnowledgeSearch
from app.parking_knowledge.services.chunking_service import ChunkingService


class ParkingKnowledgeService:
    def __init__(
        self,
        uow: Annotated[UnitOfWork, Depends(UnitOfWork)],
        repository: Annotated[ParkingKnowledgeRepository, Depends(ParkingKnowledgeRepository)],
        chunking: Annotated[ChunkingService, Depends(ChunkingService)],
        embeddings: Annotated[EmbeddingClient, Depends(EmbeddingClient)],
    ) -> None:
        self._uow = uow
        self._chunking = chunking
        self._repository = repository
        self._embeddings = embeddings

    async def chunk_parking_pdf(self, source: BinaryIO) -> None:
        sections = await run_in_threadpool(self._chunking.extract_sections, source)
        try:
            documents = [ParkingDocumentCreate(title=s["title"], content=s["text"]) for s in sections]
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail=exc.errors()[0]["msg"]) from exc

        try:
            for document in documents:
                embedding = await self._embeddings.embed(document.embedding_text)
                await run_in_threadpool(
                    self._repository.create,
                    title=document.title,
                    content=document.content,
                    embedding_model=self._embeddings.model,
                    embedding=embedding,
                )
        except Exception:
            await run_in_threadpool(self._uow.rollback)
            raise
        await run_in_threadpool(self._uow.commit)

    async def create_document(self, data: ParkingDocumentCreate) -> ParkingDocument:
        embedding = await self._embeddings.embed(data.embedding_text)
        document = await run_in_threadpool(
            self._repository.create,
            title=data.title,
            content=data.content,
            embedding_model=self._embeddings.model,
            embedding=embedding,
        )

        await run_in_threadpool(self._uow.commit)
        return document

    def list_documents(self, limit: int, offset: int) -> Sequence[ParkingDocument]:
        return self._repository.list_documents(limit, offset)

    def get_document(self, document_id: int) -> ParkingDocument:
        document = self._repository.get_document(document_id)
        if document is None:
            raise HTTPException(status_code=404, detail="Parking document not found")
        return document

    async def update_document(self, document_id: int, data: ParkingDocumentCreate) -> ParkingDocument:
        await run_in_threadpool(self.get_document, document_id)
        embedding = await self._embeddings.embed(data.embedding_text)
        document = await run_in_threadpool(
            self._repository.update,
            document_id,
            title=data.title,
            content=data.content,
            embedding_model=self._embeddings.model,
            embedding=embedding,
        )
        if document is None:
            raise HTTPException(status_code=404, detail="Parking document not found")
        return document

    async def search_knowledge(self, data: ParkingKnowledgeSearch) -> list[ParkingKnowledgeMatch]:
        embedding = await self._embeddings.embed(data.query, is_query=True)
        matches = await run_in_threadpool(
            self._repository.search,
            embedding=embedding,
            embedding_model=self._embeddings.model,
            limit=data.limit,
            min_similarity=data.min_similarity,
        )
        return [ParkingKnowledgeMatch.model_validate(match) for match in matches]
