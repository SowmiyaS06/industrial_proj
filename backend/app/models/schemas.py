from pydantic import BaseModel, Field


class UploadResponse(BaseModel):
    document_id: str


class AskRequest(BaseModel):
    document_id: str = Field(..., description="Mongo document id returned by /upload")
    question: str = Field(..., min_length=3, max_length=2000)
    top_k: int = Field(5, ge=5, le=5, description="Fixed retrieval depth for stable RAG behavior")


class AskResponse(BaseModel):
    answer: str


class SummarizeRequest(BaseModel):
    document_id: str


class SummarizeResponse(BaseModel):
    summary: str
