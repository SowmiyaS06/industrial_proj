import logging
from datetime import UTC, datetime
from functools import partial
from pathlib import Path

from bson import ObjectId
from fastapi import APIRouter, File, HTTPException, UploadFile, status
from starlette.concurrency import run_in_threadpool

from app.config import get_settings
from app.db.mongo import get_documents_collection, get_queries_collection
from app.models.schemas import (
    AskRequest,
    AskResponse,
    SummarizeRequest,
    SummarizeResponse,
    UploadResponse,
)
from app.services.embedding_service import build_and_save_index, load_chunks
from app.services.pdf_service import chunk_text, clean_text, extract_text_from_pdf, save_pdf
from app.services.rag_service import answer_with_rag
from app.services.summary_service import summarize_document


logger = logging.getLogger(__name__)
router = APIRouter(tags=["pdf"])


def _relative_from_base(path_str: str) -> str:
    settings = get_settings()
    path = Path(path_str)
    try:
        return str(path.resolve().relative_to(settings.base_dir_path.resolve()))
    except Exception:
        return str(path)


def _resolve_from_base(path_str: str) -> str:
    settings = get_settings()
    path = Path(path_str)
    if path.is_absolute():
        return str(path)
    return str((settings.base_dir_path / path).resolve())


@router.post("/upload", response_model=UploadResponse)
async def upload_pdf(file: UploadFile = File(...)) -> UploadResponse:
    settings = get_settings()
    now = datetime.now(UTC)
    documents = get_documents_collection()

    try:
        saved_pdf = await save_pdf(file)
        raw_text = await run_in_threadpool(extract_text_from_pdf, saved_pdf.file_path)
        cleaned_text = await run_in_threadpool(clean_text, raw_text)
        chunks = await run_in_threadpool(chunk_text, cleaned_text, 700, 100)

        if not chunks:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No readable text found in the uploaded PDF.",
            )

        document_oid = ObjectId()
        document_id = str(document_oid)
        artifacts = await run_in_threadpool(partial(build_and_save_index, document_id=document_id, chunks=chunks))

        payload = {
            "_id": document_oid,
            "filename": saved_pdf.filename,
            "file_path": _relative_from_base(saved_pdf.file_path),
            "file_hash": saved_pdf.file_hash,
            "file_size_bytes": saved_pdf.file_size_bytes,
            "uploaded_at": now,
            "chunk_count": len(chunks),
            "index_path": _relative_from_base(artifacts.index_path),
            "chunks_path": _relative_from_base(artifacts.chunks_path),
            "summary": "",
            "summary_updated_at": None,
        }
        if settings.store_extracted_text:
            payload["extracted_text"] = cleaned_text

        await run_in_threadpool(documents.insert_one, payload)
        logger.info("Uploaded and indexed PDF: %s (%s chunks)", saved_pdf.filename, len(chunks))

        return UploadResponse(document_id=document_id)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Upload failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Upload processing failed: {exc}",
        ) from exc


@router.post("/ask", response_model=AskResponse)
async def ask_question(request: AskRequest) -> AskResponse:
    documents = get_documents_collection()
    queries = get_queries_collection()
    normalized_question = request.question.strip()

    try:
        document = await run_in_threadpool(documents.find_one, {"_id": ObjectId(request.document_id)})
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid document_id format.",
        )

    if not document:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    if not normalized_question:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="question cannot be empty.")

    cached_answer = await run_in_threadpool(
        queries.find_one,
        {"document_id": request.document_id, "question": normalized_question},
        {"answer": 1},
        sort=[("asked_at", -1)],
    )
    if cached_answer and cached_answer.get("answer"):
        return AskResponse(answer=str(cached_answer["answer"]))

    index_path = _resolve_from_base(document["index_path"])
    chunks_path = _resolve_from_base(document["chunks_path"])

    answer, _ = await run_in_threadpool(
        partial(
            answer_with_rag,
            question=normalized_question,
            index_path=index_path,
            chunks_path=chunks_path,
            top_k=request.top_k,
        )
    )

    await run_in_threadpool(
        queries.insert_one,
        {
            "document_id": request.document_id,
            "question": normalized_question,
            "answer": answer,
            "asked_at": datetime.now(UTC),
        }
    )

    return AskResponse(answer=answer)


@router.post("/summarize", response_model=SummarizeResponse)
async def summarize_pdf(request: SummarizeRequest) -> SummarizeResponse:
    documents = get_documents_collection()

    try:
        document = await run_in_threadpool(documents.find_one, {"_id": ObjectId(request.document_id)})
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid document_id format.",
        )

    if not document:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    existing_summary = (document.get("summary") or "").strip()
    if existing_summary:
        return SummarizeResponse(summary=existing_summary)

    if document.get("extracted_text"):
        full_text = document["extracted_text"]
    else:
        chunks_path = _resolve_from_base(document["chunks_path"])
        chunks = await run_in_threadpool(load_chunks, chunks_path)
        full_text = "\n\n".join(chunks)

    summary = await run_in_threadpool(summarize_document, full_text)
    await run_in_threadpool(
        documents.update_one,
        {"_id": ObjectId(request.document_id)},
        {
            "$set": {
                "summary": summary,
                "summary_updated_at": datetime.now(UTC),
            }
        },
    )

    return SummarizeResponse(summary=summary)
