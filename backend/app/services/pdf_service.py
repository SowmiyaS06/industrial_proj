import hashlib
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import List

import pdfplumber
from fastapi import HTTPException, UploadFile, status

from app.config import get_settings


READ_CHUNK_SIZE = 1024 * 1024
MIN_CHUNK_WORDS = 500
MAX_CHUNK_WORDS = 800
DEFAULT_OVERLAP_WORDS = 100


@dataclass
class SavedPDF:
    file_path: str
    filename: str
    file_hash: str
    file_size_bytes: int


def ensure_storage_dirs() -> None:
    settings = get_settings()
    settings.upload_dir_path.mkdir(parents=True, exist_ok=True)
    settings.faiss_dir_path.mkdir(parents=True, exist_ok=True)


async def save_pdf(upload_file: UploadFile) -> SavedPDF:
    settings = get_settings()
    ensure_storage_dirs()

    filename = (upload_file.filename or "uploaded.pdf").strip()
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF uploads are supported.",
        )

    destination_name = f"{uuid.uuid4().hex}_{Path(filename).name}"
    destination = settings.upload_dir_path / destination_name

    hasher = hashlib.sha256()
    total_size = 0
    first_chunk: bytes | None = None
    max_size_bytes = settings.max_file_size_mb * 1024 * 1024

    with destination.open("wb") as out_file:
        while True:
            chunk = await upload_file.read(READ_CHUNK_SIZE)
            if not chunk:
                break

            if first_chunk is None:
                first_chunk = chunk

            total_size += len(chunk)
            if total_size > max_size_bytes:
                out_file.close()
                destination.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=f"PDF exceeds {settings.max_file_size_mb}MB size limit.",
                )

            hasher.update(chunk)
            out_file.write(chunk)

    await upload_file.close()

    if not first_chunk or not first_chunk.startswith(b"%PDF"):
        destination.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file is not a valid PDF.",
        )

    return SavedPDF(
        file_path=str(destination.resolve()),
        filename=Path(filename).name,
        file_hash=hasher.hexdigest(),
        file_size_bytes=total_size,
    )


def extract_text_from_pdf(file_path: str) -> str:
    pages: list[str] = []
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text() or ""
            if page_text.strip():
                pages.append(page_text)
    return "\n".join(pages)


def clean_text(raw_text: str) -> str:
    text = raw_text.replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    return "\n".join(lines).strip()


def chunk_text(text: str, chunk_words: int = 700, overlap_words: int = 100) -> List[str]:
    if not text:
        return []

    words = text.split()
    if not words:
        return []

    bounded_chunk_words = min(max(chunk_words, MIN_CHUNK_WORDS), MAX_CHUNK_WORDS)
    bounded_overlap_words = DEFAULT_OVERLAP_WORDS if overlap_words != DEFAULT_OVERLAP_WORDS else overlap_words
    bounded_overlap_words = min(bounded_overlap_words, bounded_chunk_words - 1)

    chunks: list[str] = []
    step = max(1, bounded_chunk_words - bounded_overlap_words)
    for start in range(0, len(words), step):
        chunk = words[start : start + bounded_chunk_words]
        if chunk:
            chunks.append(" ".join(chunk))

    return chunks
