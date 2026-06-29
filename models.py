"""Pydantic request/response schemas for the Company Knowledge Base API."""

from __future__ import annotations

from pydantic import BaseModel, Field


# --------------------------------------------------------------------- inputs


class TextDocumentRequest(BaseModel):
    """Ingest raw text as a document (no file upload)."""

    title: str = Field(..., min_length=1, description="Human-readable document title")
    content: str = Field(..., min_length=1, description="Full document text")
    department: str | None = Field(
        default=None, description="Owning department, e.g. 'engineering'"
    )
    tags: list[str] = Field(default_factory=list, description="Freeform tags")


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1)
    department: str | None = Field(
        default=None, description="Restrict search to one department"
    )


class ChatMessage(BaseModel):
    role: str = Field(..., description="'user' or 'assistant'")
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(..., min_length=1)
    department: str | None = None


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1)
    top_k: int | None = Field(default=None, ge=1, le=50)
    department: str | None = None


# -------------------------------------------------------------------- outputs


class Citation(BaseModel):
    ref: int
    document_id: str | None = None
    source: str | None = None
    title: str | None = None
    department: str | None = None
    relevance: float | None = None


class AnswerResponse(BaseModel):
    question: str
    answer: str
    grounded: bool = Field(
        ..., description="True when the answer came from the knowledge base"
    )
    citations: list[Citation] = Field(default_factory=list)
    top_relevance: float = 0.0
    model: str


class ChatResponse(BaseModel):
    answer: str
    grounded: bool
    citations: list[Citation] = Field(default_factory=list)
    model: str


class SearchHit(BaseModel):
    text: str
    relevance: float
    document_id: str | None = None
    source: str | None = None
    title: str | None = None
    department: str | None = None
    chunk_index: int | None = None


class SearchResponse(BaseModel):
    query: str
    hits: list[SearchHit]
    count: int


class DocumentSummary(BaseModel):
    document_id: str
    source: str | None = None
    title: str | None = None
    department: str | None = None
    tags: list[str] = Field(default_factory=list)
    created_at: str | None = None
    chunk_count: int


class IngestResponse(BaseModel):
    document_id: str
    title: str
    source: str
    department: str
    chunk_count: int
    message: str


class DeleteResponse(BaseModel):
    document_id: str
    deleted_chunks: int
    message: str


class StatsResponse(BaseModel):
    documents: int
    chunks: int
