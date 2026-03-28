import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import List

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

from app.config import get_settings


_embedder: SentenceTransformer | None = None
EMBED_BATCH_SIZE = 64


@dataclass
class IndexArtifacts:
    index_path: str
    chunks_path: str
    vector_count: int
    vector_dim: int


def get_embedder() -> SentenceTransformer:
    global _embedder
    if _embedder is None:
        settings = get_settings()
        _embedder = SentenceTransformer(settings.embedding_model_name)
    return _embedder


def _normalize(vectors: np.ndarray) -> np.ndarray:
    vectors = np.asarray(vectors, dtype=np.float32)
    faiss.normalize_L2(vectors)
    return vectors


def _artifact_paths(document_id: str) -> tuple[Path, Path]:
    settings = get_settings()
    base = settings.faiss_dir_path
    base.mkdir(parents=True, exist_ok=True)
    return (base / f"{document_id}.faiss", base / f"{document_id}.chunks.json")


def _cache_key(path: str) -> tuple[str, int]:
    p = Path(path).resolve()
    stat = p.stat()
    return str(p), stat.st_mtime_ns


@lru_cache(maxsize=64)
def _read_index_cached(index_path: str, index_mtime_ns: int) -> faiss.Index:
    del index_mtime_ns
    return faiss.read_index(index_path)


@lru_cache(maxsize=64)
def _read_chunks_cached(chunks_path: str, chunks_mtime_ns: int) -> list[str]:
    del chunks_mtime_ns
    return json.loads(Path(chunks_path).read_text(encoding="utf-8"))


def build_and_save_index(document_id: str, chunks: List[str]) -> IndexArtifacts:
    if not chunks:
        raise ValueError("Cannot build FAISS index for empty chunks.")

    embedder = get_embedder()
    vectors = embedder.encode(
        chunks,
        convert_to_numpy=True,
        batch_size=EMBED_BATCH_SIZE,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    vectors = np.asarray(vectors, dtype=np.float32)

    dimension = int(vectors.shape[1])
    index = faiss.IndexFlatIP(dimension)
    index.add(vectors)

    index_path, chunks_path = _artifact_paths(document_id)
    faiss.write_index(index, str(index_path))
    chunks_path.write_text(json.dumps(chunks, ensure_ascii=True), encoding="utf-8")

    return IndexArtifacts(
        index_path=str(index_path.resolve()),
        chunks_path=str(chunks_path.resolve()),
        vector_count=int(vectors.shape[0]),
        vector_dim=dimension,
    )


def search_chunks(
    query: str,
    index_path: str,
    chunks_path: str,
    top_k: int = 5,
) -> list[dict]:
    index_key = _cache_key(index_path)
    chunks_key = _cache_key(chunks_path)
    index = _read_index_cached(*index_key)
    chunks = _read_chunks_cached(*chunks_key)

    query_vec = _encode_query_vector(query)

    top_k = max(1, min(top_k, len(chunks)))
    scores, indices = index.search(query_vec, top_k)

    results: list[dict] = []
    for idx, score in zip(indices[0], scores[0]):
        idx_int = int(idx)
        if idx_int < 0 or idx_int >= len(chunks):
            continue
        results.append({"text": chunks[idx_int], "score": float(score)})
    return results


@lru_cache(maxsize=512)
def _encode_query_vector(query: str) -> np.ndarray:
    embedder = get_embedder()
    query_vec = embedder.encode(
        [query],
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return np.asarray(query_vec, dtype=np.float32)


def load_chunks(chunks_path: str) -> List[str]:
    return json.loads(Path(chunks_path).read_text(encoding="utf-8"))
