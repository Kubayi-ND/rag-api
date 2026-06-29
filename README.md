# Company Knowledge Base API

A self-hosted **"ChatGPT for your company"**. Ingest internal documentation,
policies, runbooks, and wikis, then let employees ask questions in plain English
and get **grounded, cited answers** drawn only from your own documents.

Built to **retain institutional knowledge** as people come and go, and to **speed
up onboarding** so new hires can self-serve answers instead of interrupting the
team. Runs entirely on your own infrastructure (FastAPI + ChromaDB + Ollama), so
internal knowledge never leaves your network.

## Why this exists

When an experienced employee leaves, their knowledge usually leaves with them.
This service captures that knowledge in a searchable, conversational form:

- **Knowledge retention** — documents are embedded once and stay searchable forever.
- **Faster onboarding** — new hires ask the assistant instead of pinging seniors.
- **Trustworthy answers** — every answer cites its source documents, and the
  assistant says *"I don't have that information"* instead of making things up.

## Key properties

- **Grounded RAG with citations.** Answers come only from retrieved company docs.
  Each answer returns the source documents it used. No hallucinated company policy.
- **Multi-format ingestion.** Upload PDF, DOCX, TXT, or Markdown, or post raw text.
- **Document management.** List, inspect, and delete documents at runtime.
- **Departments & tags.** Scope answers to a department (e.g. only HR docs).
- **Streaming.** Token-by-token NDJSON streaming for `/ask` and `/chat`.
- **Self-hosted & private.** No external API keys; embeddings and generation run
  locally via Ollama.
- **Production-shaped.** Env-driven config, optional API-key auth, Docker, health
  and readiness probes, structured logging.

## Architecture

```
Upload / ingest                 Ask / chat
     │                              │
     ▼                              ▼
 ingestion.py                   main.py (FastAPI)
 parse + chunk                  retrieve → ground → cite
     │                              │
     ▼                              ▼
 knowledge_base.py  ◄────────►  llm_service.py
 ChromaDB (vectors,             Ollama LLM
 metadata, filtering)           (grounded prompt)
     │                              │
     └──────── Ollama embeddings ───┘
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for the full request flow and module map.

## Quick start (local)

Prerequisites: [Ollama](https://ollama.com) installed and running.

```bash
# 1. Pull the models (one time)
ollama pull nomic-embed-text
ollama pull qwen2.5:0.5b

# 2. Install dependencies
python -m venv venv
venv\Scripts\activate        # Windows  (use: source venv/bin/activate on macOS/Linux)
pip install -r requirements.txt

# 3. (optional) configure
copy .env.example .env       # then edit values

# 4. Run the API
python main.py
# API docs: http://localhost:8000/docs
```

## Quick start (Docker)

```bash
docker compose up -d --build
# Pull models into the Ollama container (one time):
docker exec kb-ollama ollama pull nomic-embed-text
docker exec kb-ollama ollama pull qwen2.5:0.5b
```

## Seed the knowledge base

Bulk-ingest a folder of docs (PDF/DOCX/TXT/MD):

```bash
python ingest_folder.py ./sample_docs --department hr --tags handbook --recursive
```

Or upload a single file over HTTP:

```bash
curl -F "file=@./sample_docs/employee-handbook.md" \
     -F "department=people" -F "tags=handbook,policy" \
     http://localhost:8000/documents/upload
```

## API

| Method | Path | Purpose |
|--------|------|---------|
| GET    | `/` | API overview |
| GET    | `/health` | Liveness |
| GET    | `/ready` | Readiness (checks ChromaDB + Ollama) |
| GET    | `/stats` | Document and chunk counts |
| POST   | `/documents/upload` | Upload a file (multipart) |
| POST   | `/documents/text` | Add a document from raw text |
| GET    | `/documents` | List documents |
| GET    | `/documents/{id}` | Document metadata |
| DELETE | `/documents/{id}` | Delete a document |
| POST   | `/search` | Semantic search (no LLM) |
| POST   | `/ask` | Grounded answer + citations |
| POST   | `/ask/stream` | Streaming answer (NDJSON) |
| POST   | `/chat` | Multi-turn grounded chat |
| POST   | `/chat/stream` | Streaming chat (NDJSON) |

### Example: ask a question

```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "How many PTO days do full-time employees get?"}'
```

```json
{
  "question": "How many PTO days do full-time employees get?",
  "answer": "Full-time employees accrue 20 days of PTO per year [1]...",
  "grounded": true,
  "citations": [
    {"ref": 1, "source": "employee-handbook.md", "title": "employee-handbook",
     "department": "hr", "relevance": 0.71}
  ],
  "top_relevance": 0.71,
  "model": "qwen2.5:0.5b"
}
```

When the knowledge base has no relevant content, `grounded` is `false` and the
answer says the information isn't documented, instead of guessing.

### Streaming format (NDJSON)

`/ask/stream` and `/chat/stream` emit one JSON object per line:

```
{"type": "metadata", "data": {"grounded": true, "citations": [...]}}
{"type": "content",  "data": "Full-time employees "}
{"type": "content",  "data": "accrue 20 days..."}
{"type": "done",     "data": null}
```

## Configuration

All settings come from environment variables or `.env` (see
[.env.example](.env.example)). Highlights:

| Variable | Default | Description |
|----------|---------|-------------|
| `LLM_MODEL` | `qwen2.5:0.5b` | Ollama generation model |
| `EMBEDDING_MODEL` | `nomic-embed-text` | Ollama embedding model |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama endpoint |
| `COLLECTION_NAME` | `company_knowledge` | ChromaDB collection |
| `TOP_K_RESULTS` | `5` | Chunks retrieved per query |
| `RELEVANCE_THRESHOLD` | `0.35` | Min score to treat as a KB hit |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `1000` / `150` | Chunking (characters) |
| `API_KEY` | *(empty)* | When set, protected routes require `X-API-Key` |
| `CORS_ORIGINS` | localhost dev URLs | Allowed frontend origins |

For a larger, higher-quality model, set `LLM_MODEL` to e.g. `qwen2.5:7b` or
`llama3.1:8b` and pull it in Ollama. No code changes needed.

## Authentication

Set `API_KEY` to require the `X-API-Key` header on all document and query
endpoints. Leave it empty for local development.

```bash
curl -X POST http://localhost:8000/ask \
  -H "X-API-Key: your-key" -H "Content-Type: application/json" \
  -d '{"question": "..."}'
```

## Testing

```bash
python test_api.py   # in-process smoke tests; retrieval tests need Ollama
```

## Tech stack

FastAPI · ChromaDB · Ollama (local LLM + embeddings) · pypdf · python-docx
