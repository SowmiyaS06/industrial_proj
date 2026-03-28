import re
from concurrent.futures import ThreadPoolExecutor
from typing import List

from openai import OpenAI
from openai import OpenAIError

from app.config import get_settings


_openai_client: OpenAI | None = None
SUMMARY_MAP_WORDS = 1800
SUMMARY_SHORT_DOC_WORDS = 260
SUMMARY_MAX_MAP_WORKERS = 3


def _split_words(text: str, max_words: int = 1200) -> List[str]:
    words = text.split()
    if not words:
        return []

    chunks: list[str] = []
    for i in range(0, len(words), max_words):
        chunks.append(" ".join(words[i : i + max_words]))
    return chunks


def _extractive_summary(text: str, max_sentences: int = 6) -> str:
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    sentences = [s.strip() for s in sentences if s.strip()]
    if not sentences:
        return "No summary could be generated from this document."
    return " ".join(sentences[:max_sentences])


def _get_openai_client() -> OpenAI | None:
    global _openai_client
    settings = get_settings()
    if not settings.openai_api_key:
        return None

    if _openai_client is None:
        default_headers: dict[str, str] = {}
        if settings.openai_site_url:
            default_headers["HTTP-Referer"] = settings.openai_site_url
        if settings.openai_app_title:
            default_headers["X-Title"] = settings.openai_app_title

        client_kwargs: dict = {
            "api_key": settings.openai_api_key,
            "timeout": 20.0,
        }
        if settings.openai_base_url.strip():
            client_kwargs["base_url"] = settings.openai_base_url.strip()
        if default_headers:
            client_kwargs["default_headers"] = default_headers

        _openai_client = OpenAI(**client_kwargs)
    return _openai_client


def _summarize_with_openai(text: str) -> str:
    settings = get_settings()
    client = _get_openai_client()
    if client is None:
        return _extractive_summary(text)

    try:
        response = client.responses.create(
            model=settings.openai_model,
            input=(
                "Summarize the following document content clearly and concisely. "
                "Focus on key points, findings, and important conclusions.\n\n"
                f"CONTENT:\n{text}"
            ),
            temperature=0.2,
            max_output_tokens=220,
        )
        answer = (response.output_text or "").strip()
        return answer or _extractive_summary(text)
    except OpenAIError:
        return _extractive_summary(text)
    except Exception:
        return _extractive_summary(text)


def summarize_document(full_text: str) -> str:
    if not full_text.strip():
        return "The document has no extractable text to summarize."

    if len(full_text.split()) <= SUMMARY_SHORT_DOC_WORDS:
        # Fast path for very short files avoids a network round trip.
        return _extractive_summary(full_text)

    map_chunks = _split_words(full_text, max_words=SUMMARY_MAP_WORDS)
    if len(map_chunks) <= 1:
        return _summarize_with_openai(full_text)

    workers = min(SUMMARY_MAX_MAP_WORKERS, len(map_chunks))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        partials = list(pool.map(_summarize_with_openai, map_chunks))

    merged = "\n".join(partials)
    return _summarize_with_openai(merged)
