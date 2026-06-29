"""Company Knowledge Base API.

A self-hosted "ChatGPT for your company": ingest internal documentation, then
let employees ask questions and get grounded, cited answers. Built to retain
institutional knowledge as people come and go, and to speed up onboarding.
"""

from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from auth import require_api_key
from config import settings
from ingestion import (
    SUPPORTED_EXTENSIONS,
    UnsupportedFileType,
    chunk_text,
    normalize_text,
    parse_and_chunk,
)
from knowledge_base import KnowledgeBase
from llm_service import LLMService
from logging_config import configure_logging
from models import (
    AnswerResponse,
    AskRequest,
    ChatRequest,
    ChatResponse,
    DeleteResponse,
    DocumentSummary,
    IngestResponse,
    SearchRequest,
    SearchResponse,
    StatsResponse,
    TextDocumentRequest,
)

logger = logging.getLogger(__name__)

# Service singletons, initialized on startup.
kb: KnowledgeBase | None = None
llm: LLMService | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize services on startup."""
    global kb, llm
    configure_logging()
    logger.info("Starting %s v%s", settings.app_name, settings.app_version)
    try:
        kb = KnowledgeBase()
        llm = LLMService()
        logger.info("Services initialized (collection=%s)", settings.collection_name)
    except Exception:  # noqa: BLE001 - log and continue; /ready will report unhealthy
        logger.exception("Failed to initialize services")
    yield
    logger.info("Shutting down")


app = FastAPI(
    title=settings.app_name,
    description=(
        "Self-hosted company knowledge base with grounded, cited RAG. "
        "Ingest internal docs; ask questions; retain knowledge across staff turnover."
    ),
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _services() -> tuple[KnowledgeBase, LLMService]:
    if kb is None or llm is None:
        raise HTTPException(status_code=503, detail="Services not initialized")
    return kb, llm


def _history_from_messages(messages: list) -> tuple[list[dict], str]:
    """Split chat messages into prior history and the latest user question."""
    last_user = next(
        (m.content for m in reversed(messages) if m.role == "user"), None
    )
    if not last_user:
        raise HTTPException(status_code=400, detail="No user message provided")
    history = [
        {"role": m.role, "content": m.content}
        for m in messages
        if m.content and m is not messages[-1]
    ]
    return history, last_user


# ----------------------------------------------------------------- meta routes


@app.get("/")
async def root():
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "description": "Self-hosted company knowledge base with grounded, cited RAG.",
        "docs": "/docs",
        "endpoints": {
            "health": "GET /health",
            "ready": "GET /ready",
            "stats": "GET /stats",
            "upload_document": "POST /documents/upload (multipart file)",
            "add_text_document": "POST /documents/text",
            "list_documents": "GET /documents",
            "get_document": "GET /documents/{document_id}",
            "delete_document": "DELETE /documents/{document_id}",
            "search": "POST /search (semantic search, no LLM)",
            "ask": "POST /ask (grounded answer + citations)",
            "ask_stream": "POST /ask/stream (NDJSON stream)",
            "chat": "POST /chat (multi-turn, grounded)",
            "chat_stream": "POST /chat/stream (NDJSON stream)",
        },
        "supported_uploads": sorted(SUPPORTED_EXTENSIONS),
    }


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "services": {"knowledge_base": kb is not None, "llm": llm is not None},
    }


@app.get("/ready")
async def ready_probe():
    """Readiness probe: confirms the vector store and Ollama are reachable."""
    checks = {"knowledge_base": False, "ollama": False}
    detail = {}
    if kb is not None:
        try:
            kb.collection.count()
            checks["knowledge_base"] = True
        except Exception as exc:  # noqa: BLE001
            detail["knowledge_base"] = str(exc)
    if llm is not None:
        try:
            llm.client.list()
            checks["ollama"] = True
        except Exception as exc:  # noqa: BLE001
            detail["ollama"] = str(exc)
    ok = all(checks.values())
    if not ok:
        raise HTTPException(
            status_code=503, detail={"ready": False, "checks": checks, "errors": detail}
        )
    return {"ready": True, "checks": checks}


@app.get("/stats", response_model=StatsResponse, dependencies=[Depends(require_api_key)])
async def stats():
    knowledge, _ = _services()
    return StatsResponse(**knowledge.stats())


# ------------------------------------------------------------ document routes


@app.post(
    "/documents/upload",
    response_model=IngestResponse,
    dependencies=[Depends(require_api_key)],
)
async def upload_document(
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    department: str | None = Form(default=None),
    tags: str | None = Form(default=None),
):
    """Upload a file (PDF, DOCX, TXT, MD) and add it to the knowledge base."""
    knowledge, _ = _services()

    data = await file.read()
    size_mb = len(data) / (1024 * 1024)
    if size_mb > settings.max_upload_mb:
        raise HTTPException(
            status_code=413,
            detail=f"File too large ({size_mb:.1f} MB). Max is {settings.max_upload_mb} MB.",
        )

    try:
        parsed = parse_and_chunk(file.filename or "upload", data)
    except UnsupportedFileType as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"Failed to parse file: {exc}") from exc

    if not parsed.chunks:
        raise HTTPException(status_code=400, detail="No extractable text in file")

    document_id = uuid.uuid4().hex
    tag_list = [t.strip() for t in (tags or "").split(",") if t.strip()]
    doc_title = title or file.filename or document_id

    chunk_count = knowledge.add_document(
        document_id,
        parsed.chunks,
        source=file.filename or doc_title,
        title=doc_title,
        department=department,
        tags=tag_list,
    )

    return IngestResponse(
        document_id=document_id,
        title=doc_title,
        source=file.filename or doc_title,
        department=(department or "general").strip().lower(),
        chunk_count=chunk_count,
        message=f"Indexed '{doc_title}' into {chunk_count} chunks.",
    )


@app.post(
    "/documents/text",
    response_model=IngestResponse,
    dependencies=[Depends(require_api_key)],
)
async def add_text_document(request: TextDocumentRequest):
    """Add a document from raw text (no file upload)."""
    knowledge, _ = _services()

    chunks = chunk_text(normalize_text(request.content))
    if not chunks:
        raise HTTPException(status_code=400, detail="No content to index")

    document_id = uuid.uuid4().hex
    chunk_count = knowledge.add_document(
        document_id,
        chunks,
        source=request.title,
        title=request.title,
        department=request.department,
        tags=request.tags,
    )

    return IngestResponse(
        document_id=document_id,
        title=request.title,
        source=request.title,
        department=(request.department or "general").strip().lower(),
        chunk_count=chunk_count,
        message=f"Indexed '{request.title}' into {chunk_count} chunks.",
    )


@app.get(
    "/documents",
    response_model=list[DocumentSummary],
    dependencies=[Depends(require_api_key)],
)
async def list_documents():
    knowledge, _ = _services()
    return [DocumentSummary(**d) for d in knowledge.list_documents()]


@app.get(
    "/documents/{document_id}",
    response_model=DocumentSummary,
    dependencies=[Depends(require_api_key)],
)
async def get_document(document_id: str):
    knowledge, _ = _services()
    doc = knowledge.get_document(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return DocumentSummary(**doc)


@app.delete(
    "/documents/{document_id}",
    response_model=DeleteResponse,
    dependencies=[Depends(require_api_key)],
)
async def delete_document(document_id: str):
    knowledge, _ = _services()
    deleted = knowledge.delete_document(document_id)
    if deleted == 0:
        raise HTTPException(status_code=404, detail="Document not found")
    return DeleteResponse(
        document_id=document_id,
        deleted_chunks=deleted,
        message=f"Deleted document and {deleted} chunks.",
    )


# --------------------------------------------------------------- query routes


@app.post("/search", response_model=SearchResponse, dependencies=[Depends(require_api_key)])
async def search(request: SearchRequest):
    """Semantic search over the knowledge base (no LLM generation)."""
    knowledge, _ = _services()
    result = knowledge.search(
        request.query, n_results=request.top_k, department=request.department
    )
    hits = result["hits"]
    return SearchResponse(query=request.query, hits=hits, count=len(hits))


@app.post("/ask", response_model=AnswerResponse, dependencies=[Depends(require_api_key)])
async def ask(request: AskRequest):
    """Answer a question with grounded, cited RAG."""
    knowledge, model = _services()
    try:
        result = knowledge.search(request.question, department=request.department)
        answer = model.answer(request.question, result)
        return AnswerResponse(
            question=request.question,
            answer=answer["answer"],
            grounded=answer["grounded"],
            citations=answer["citations"],
            top_relevance=answer["top_relevance"],
            model=model.model,
        )
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.exception("ask failed")
        raise HTTPException(status_code=500, detail=f"Error answering: {exc}") from exc


@app.post("/ask/stream", dependencies=[Depends(require_api_key)])
async def ask_stream(request: AskRequest):
    """Stream a grounded answer as NDJSON."""
    knowledge, model = _services()
    result = knowledge.search(request.question, department=request.department)

    def generate():
        yield from model.answer_stream(request.question, result)

    return StreamingResponse(generate(), media_type="application/x-ndjson")


@app.post("/chat", response_model=ChatResponse, dependencies=[Depends(require_api_key)])
async def chat(request: ChatRequest):
    """Multi-turn chat grounded in the knowledge base."""
    knowledge, model = _services()
    history, question = _history_from_messages(request.messages)
    try:
        result = knowledge.search(question, department=request.department)
        answer = model.answer(question, result, history=history)
        return ChatResponse(
            answer=answer["answer"],
            grounded=answer["grounded"],
            citations=answer["citations"],
            model=model.model,
        )
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.exception("chat failed")
        raise HTTPException(status_code=500, detail=f"Error in chat: {exc}") from exc


@app.post("/chat/stream", dependencies=[Depends(require_api_key)])
async def chat_stream(request: ChatRequest):
    """Stream a multi-turn grounded chat answer as NDJSON."""
    knowledge, model = _services()
    history, question = _history_from_messages(request.messages)
    result = knowledge.search(question, department=request.department)

    def generate():
        yield from model.answer_stream(question, result, history=history)

    return StreamingResponse(generate(), media_type="application/x-ndjson")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=settings.api_host, port=settings.api_port)
