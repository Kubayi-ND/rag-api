# Architecture

Self-hosted company knowledge base with grounded, cited RAG. The system has two
flows: **ingestion** (documents in) and **retrieval** (questions out). Both share
the same ChromaDB collection and Ollama models.

## Module map

| File | Responsibility |
|------|----------------|
| `config.py` | Env-driven settings (`pydantic-settings`). Single source of truth. |
| `ingestion.py` | Parse PDF/DOCX/TXT/MD into text; chunk with sentence-aware overlap. |
| `knowledge_base.py` | ChromaDB wrapper. Add/list/get/delete documents, search with relevance + department filter, stats. |
| `llm_service.py` | Grounded RAG over Ollama. Builds cited context, refuses to fabricate, streams. |
| `models.py` | Pydantic request/response schemas. |
| `auth.py` | Optional `X-API-Key` dependency. |
| `logging_config.py` | Structured logging setup. |
| `main.py` | FastAPI app, lifespan, routes. |
| `ingest_folder.py` | CLI to bulk-ingest a docs folder directly into ChromaDB. |

## Ingestion flow

```
file / raw text
      │
      ▼
ingestion.extract_text()        # pypdf / python-docx / utf-8 decode
      │
      ▼
ingestion.chunk_text()          # paragraph → sentence split, overlap
      │
      ▼
knowledge_base.add_document()   # 1 document_id → N chunk rows
      │                           each chunk tagged with metadata:
      │                           {document_id, source, title, department,
      ▼                            tags, chunk_index, created_at}
ChromaDB (Ollama embeddings)
```

A document is the unit of management: re-uploading replaces all its chunks,
deleting removes them all. Metadata makes every chunk traceable to its origin.

## Retrieval flow

```
POST /ask  {"question": "..."}
      │
      ▼
knowledge_base.search()
  • embed query (Ollama nomic-embed-text)
  • cosine search top_k, optional department filter
  • relevance = 1 - distance/2 ; is_relevant = any >= threshold
      │
      ├── no relevant hits ─────► honest "not in knowledge base" (grounded=false)
      │
      ▼ relevant hits
llm_service.answer()
  • build numbered context blocks: "[1] (source: x) <chunk>"
  • grounded prompt: answer ONLY from context, cite [n], else say you don't know
  • Ollama generation (qwen2.5:0.5b by default)
      │
      ▼
{ answer, grounded: true, citations: [{ref, source, title, relevance}], model }
```

The grounded prompt is the core safety mechanism. The model is instructed to use
only the supplied documents and to cite them, so it cannot present invented
details as company fact. This is essential for a knowledge-retention tool.

## Streaming

`/ask/stream` and `/chat/stream` return `application/x-ndjson`. The service emits
a `metadata` line (grounded flag + citations) first so the client can render
sources immediately, then `content` lines as tokens arrive, then `done`. Errors
during generation surface as an `error` line rather than a broken connection.

## Chat (multi-turn)

`/chat` accepts a message history. The latest user message is used for retrieval;
prior turns are passed to the model for conversational context. Retrieval still
grounds every answer, so follow-up questions stay anchored to company documents.

## Configuration & deployment

- All tunables (models, chunking, thresholds, CORS, auth) are environment
  variables — see `.env.example`.
- `Dockerfile` + `docker-compose.yml` run the API alongside an Ollama container
  with persistent volumes for both the model cache and the vector store.
- `/health` is a liveness probe; `/ready` verifies ChromaDB and Ollama are
  actually reachable before the service is considered ready.

## Swapping the model

Set `LLM_MODEL` (and pull it in Ollama). A larger model such as `qwen2.5:7b` or
`llama3.1:8b` improves answer quality with no code changes. Embeddings can be
changed via `EMBEDDING_MODEL`, but re-ingest documents after changing it so all
vectors share the same embedding space.
