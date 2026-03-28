import re
from typing import Iterable

from openai import OpenAI, OpenAIError

from app.config import get_settings
from app.services.embedding_service import search_chunks


_openai_client: OpenAI | None = None
DEFAULT_TOP_K = 5
MIN_VECTOR_SCORE = 0.15
MIN_LEXICAL_OVERLAP = 1
NOT_FOUND_MESSAGE = "Not found in document"
MAX_SEARCH_K = 20
MIN_SUPPORT_RATIO = 0.45
MIN_FAST_PATH_SCORE = 0.20
MIN_FAST_PATH_HYBRID = 0.22
FAST_LOCAL_CONTEXT_WORDS = 240
STOPWORD_TERMS = {
    "the",
    "and",
    "for",
    "with",
    "what",
    "which",
    "when",
    "where",
    "does",
    "this",
    "that",
    "from",
    "about",
    "into",
    "your",
    "have",
    "will",
    "would",
    "could",
    "should",
    "say",
    "says",
    "document",
}
BROAD_INTENT_TERMS = {
    "summarize",
    "summary",
    "main",
    "topic",
    "overview",
    "key",
    "names",
    "organizations",
    "mentioned",
    "explicitly",
}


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
            "timeout": 15.0,
        }
        if settings.openai_base_url.strip():
            client_kwargs["base_url"] = settings.openai_base_url.strip()
        if default_headers:
            client_kwargs["default_headers"] = default_headers

        _openai_client = OpenAI(**client_kwargs)
    return _openai_client


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


def _query_terms(question: str) -> set[str]:
    terms = re.findall(r"[a-zA-Z0-9]{3,}", (question or "").lower())
    filtered = {term for term in terms if term not in STOPWORD_TERMS}
    return filtered or set(terms)


def _question_intent(question: str) -> str:
    lowered = (question or "").lower()
    if any(term in lowered for term in BROAD_INTENT_TERMS):
        return "broad"
    return "specific"


def _min_required_overlap(query_terms: set[str]) -> int:
    # Require stronger lexical grounding for broad questions.
    return 1 if len(query_terms) <= 3 else 2


def _token_overlap(text: str, query_terms: set[str]) -> int:
    if not query_terms:
        return 0
    text_terms = set(re.findall(r"[a-zA-Z0-9]{3,}", (text or "").lower()))
    return len(query_terms.intersection(text_terms))


def _token_set(text: str) -> set[str]:
    return set(re.findall(r"[a-zA-Z0-9]{3,}", (text or "").lower()))


def _dedupe_retrieval(items: Iterable[dict]) -> list[dict]:
    deduped: list[dict] = []
    seen: set[str] = set()
    for item in items:
        text = _normalize_text(item.get("text", ""))
        if not text:
            continue
        # Fingerprint by normalized prefix+suffix to remove near duplicates.
        fingerprint = f"{text[:220]}::{text[-80:]}"
        if fingerprint in seen:
            continue
        seen.add(fingerprint)
        deduped.append({"text": text, "score": float(item.get("score", 0.0))})
    return deduped


def _prepare_retrieval(question: str, retrieved: Iterable[dict], top_k: int) -> list[dict]:
    query_terms = _query_terms(question)
    intent = _question_intent(question)
    query_term_count = max(len(query_terms), 1)
    min_required_overlap = _min_required_overlap(query_terms)
    ranked: list[dict] = []

    deduped = _dedupe_retrieval(retrieved)
    if not deduped:
        return []

    best_score = max(float(item["score"]) for item in deduped)
    # Dynamic threshold keeps relative quality when score scales vary by document.
    dynamic_scale = 0.45 if intent == "broad" else 0.55
    dynamic_min_score = max(MIN_VECTOR_SCORE, best_score * dynamic_scale)

    for item in deduped:
        text = item["text"]
        score = float(item["score"])
        overlap = _token_overlap(text, query_terms)
        overlap_ratio = overlap / query_term_count

        # Keep only minimally relevant candidates to reduce hallucination risk.
        if score < dynamic_min_score and overlap < min_required_overlap:
            continue

        hybrid_score = (score * 0.7) + (overlap_ratio * 0.3)

        ranked.append(
            {
                "text": text,
                "score": score,
                "overlap": overlap,
                "overlap_ratio": overlap_ratio,
                "hybrid_score": hybrid_score,
            }
        )

    ranked.sort(key=lambda x: (x["hybrid_score"], x["overlap"], x["score"]), reverse=True)
    return ranked[:top_k]


def _build_context(retrieved: list[dict]) -> str:
    blocks: list[str] = []
    for i, item in enumerate(retrieved, start=1):
        blocks.append(
            f"[Context {i} | score={item['score']:.3f} | overlap={item['overlap']} | hybrid={item['hybrid_score']:.3f}]\n"
            f"{item['text']}"
        )
    return "\n\n".join(blocks)


def _has_confident_retrieval(retrieved: list[dict]) -> bool:
    if not retrieved:
        return False

    best = retrieved[0]
    return float(best.get("score", 0.0)) >= MIN_FAST_PATH_SCORE or float(best.get("hybrid_score", 0.0)) >= MIN_FAST_PATH_HYBRID


def _is_supported_by_context(answer: str, retrieved: list[dict], question: str) -> bool:
    if not answer or answer == NOT_FOUND_MESSAGE:
        return True

    context_text = " ".join(item["text"] for item in retrieved)
    context_tokens = _token_set(context_text)
    answer_tokens = _token_set(answer)
    question_terms = _query_terms(question)

    if not answer_tokens:
        return False

    support_hits = len(answer_tokens.intersection(context_tokens))
    support_ratio = support_hits / max(len(answer_tokens), 1)
    intent = _question_intent(question)

    # Keep answer grounded both in context and question intent.
    overlap_with_question = len(answer_tokens.intersection(question_terms))
    min_required_overlap = _min_required_overlap(question_terms)
    if intent == "broad":
        min_required_overlap = 1
    return support_ratio >= MIN_SUPPORT_RATIO and overlap_with_question >= min_required_overlap


def _fallback_answer(question: str, retrieved: list[dict]) -> str:
    query_terms = _query_terms(question)
    intent = _question_intent(question)
    min_required_overlap = _min_required_overlap(query_terms)
    if not retrieved:
        return NOT_FOUND_MESSAGE

    # Conservative fallback: only return a sentence/chunk if it clearly overlaps query terms.
    for item in retrieved:
        text = item["text"]
        sentences = re.split(r"(?<=[.!?])\s+", text)
        sentences = [s.strip() for s in sentences if s.strip()]
        best_sentence = max(sentences, key=lambda s: _token_overlap(s, query_terms), default="")
        if best_sentence and _token_overlap(best_sentence, query_terms) >= min_required_overlap:
            return best_sentence

        if intent == "broad" and best_sentence:
            # For broad prompts, return a context-grounded sentence from top retrieval.
            return best_sentence

        if _token_overlap(text, query_terms) >= min_required_overlap:
            return text[:700]

    return NOT_FOUND_MESSAGE


def answer_with_rag(
    question: str,
    index_path: str,
    chunks_path: str,
    top_k: int = DEFAULT_TOP_K,
) -> tuple[str, list[dict]]:
    settings = get_settings()
    del top_k
    final_top_k = DEFAULT_TOP_K

    normalized_question = _normalize_text(question)
    if not normalized_question:
        return NOT_FOUND_MESSAGE, []

    # Fetch a few extra candidates for reranking, then keep a strict top-k output.
    search_top_k = min(max(final_top_k * 3, 10), MAX_SEARCH_K)
    raw_retrieved = search_chunks(
        normalized_question,
        index_path=index_path,
        chunks_path=chunks_path,
        top_k=search_top_k,
    )
    retrieved = _prepare_retrieval(normalized_question, raw_retrieved, top_k=final_top_k)

    if not retrieved:
        return NOT_FOUND_MESSAGE, []

    if not _has_confident_retrieval(retrieved):
        # Skip LLM call when retrieval evidence is too weak.
        return NOT_FOUND_MESSAGE, retrieved

    context = _build_context(retrieved)

    if len(context.split()) <= FAST_LOCAL_CONTEXT_WORDS:
        # For short contexts, local extraction is faster than a network LLM round trip.
        return _fallback_answer(normalized_question, retrieved), retrieved

    client = _get_openai_client()
    if client is None:
        return _fallback_answer(question, retrieved), retrieved

    try:
        response = client.responses.create(
            model=settings.openai_model,
            input=(
                "You are a strict document QA assistant.\n"
                "Rules:\n"
                "1) Answer ONLY from CONTEXT snippets below.\n"
                "2) If answer is missing, ambiguous, or unsupported, output exactly: Not found in document\n"
                "3) Do not use outside knowledge.\n"
                "4) Do not infer facts not explicitly stated in CONTEXT.\n"
                "5) If you answer, include bracket citations like [Context 2].\n"
                "6) Keep answer concise and factual.\n\n"
                f"QUESTION:\n{normalized_question}\n\n"
                "CONTEXT (authoritative source):\n"
                "--------------------\n"
                f"{context}\n"
                "--------------------"
            ),
            temperature=0,
            max_output_tokens=180,
        )
        answer = (response.output_text or "").strip()
        if not answer:
            answer = NOT_FOUND_MESSAGE

        # Enforce grounded response contract post-generation.
        if answer.lower() in {"not found", "not found in the document", "not in document"}:
            answer = NOT_FOUND_MESSAGE

        if answer != NOT_FOUND_MESSAGE and not _is_supported_by_context(answer, retrieved, normalized_question):
            answer = _fallback_answer(question, retrieved)

        if answer != NOT_FOUND_MESSAGE and not _is_supported_by_context(answer, retrieved, normalized_question):
            answer = NOT_FOUND_MESSAGE
    except OpenAIError:
        answer = _fallback_answer(question, retrieved)
    except Exception:
        answer = _fallback_answer(question, retrieved)
    return answer, retrieved
