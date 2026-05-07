# Startup Project Guide RAG API

A production-ready AI system that helps founders generate startup guidance, plans, strategies, and documents using Retrieval-Augmented Generation (RAG). Built with FastAPI, ChromaDB, and Ollama for completely local, privacy-first AI processing.

## 🎯 What It Does

This system provides a REST API with 4 core capabilities for startup founders:

1. **Answer Questions** - Ask any startup-related question and get AI-powered answers with cited sources
2. **Generate Startup Plans** - Create comprehensive project guides from startup ideas
3. **Strategic Guidance** - Get actionable strategies for topics like fundraising, customer acquisition, product development
4. **Document Generation** - Auto-generate pitch decks, business plans, investor updates, and product roadmaps

## 🏗️ Architecture

The system uses a semantic search pipeline to provide context-aware AI responses:

```
Founder Question/Idea
    ↓
FastAPI Endpoint
    ↓
ChromaDB Semantic Search (Top 5 chunks) 0657225797
    ↓
Ollama Embedding (nomic-embed-text)
    ↓
Retrieved Context + Query
    ↓
LLM Generation (qwen2.5:0.5b - LOCAL)
    ↓
JSON Response with Sources & Metadata
```

## ⚡ Quick Start

### Prerequisites

- Python 3.8+
- [Ollama](https://ollama.ai) installed and running locally
- Required models: `qwen2.5:0.5b` and `nomic-embed-text`
- Ollama server running on `http://localhost:11434`

### 1. Ensure Ollama is Running

```bash
ollama serve
# In another terminal, verify models are installed:
ollama list
```

If models are missing, pull them:
```bash
ollama pull qwen2.5:0.5b
ollama pull nomic-embed-text
```

### 2. Set Up Python Environment

```bash
cd rag-api

# Create and activate virtual environment
python -m venv venv
venv/Scripts/activate  # Windows
# or
source venv/bin/activate  # Mac/Linux

# Install dependencies
pip install -r requirements.txt
```

### 3. Build the Knowledge Base

```bash
python build_startup_kb.py
```

### 4. Start the API
```bash
python main.py
```

The API will start at `http://localhost:8000` with all services initialized.

### 5. Test the API

```bash
# Health check
curl http://localhost:8000/health

# Ask a question
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "What is product-market fit?"}'

# Generate a startup plan
curl -X POST http://localhost:8000/startup-plan \
  -H "Content-Type: application/json" \
  -d '{"idea_description": "An AI-powered customer service platform for SMBs"}'
```

Or run the full test suite:
```bash
python test_api.py
```

## 📡 API Endpoints

### `GET /health`
Health check endpoint to verify services are running.

**Response:**
```json
{
  "status": "healthy",
  "services": {
    "knowledge_base": true,
    "llm": true
  }
}
```

---

### `POST /ask`
Answer any startup-related question using RAG with AI-enriched responses.

**Request:**
```json
{
  "question": "how do I create a react.js app?"
}
```

**Response:**
```json
{
  "question": "how to create a react.js app?",
  "answer": "AI-generated answer with startup advice...",
  "context_used": ["retrieved context chunk 1", "chunk 2", ...],
  "information_source": "knowledge_base",
  "source_note": "Answer based on startup knowledge base",
  "context_analysis": {...},
  "enrichment_applied": true,
  "model": "qwen2.5:0.5b"
}
````

## 💻 Usage Examples

### Python
```python
import requests


## 📁 Project Structure

```
rag-api/
├── main.py                      # FastAPI application with 4 endpoints
├── config.py                    # Centralized configuration
├── knowledge_base.py            # ChromaDB management & retrieval
├── llm_service.py               # Ollama LLM interactions & RAG
├── startup_knowledge.txt        # Knowledge base (20+ startup topics)
├── build_startup_kb.py          # Knowledge base builder script
├── build_knowledge_base.py      # Generic KB builder (flexible)
├── test_api.py                  # Full test suite
├── requirements.txt             # Python dependencies
├── chroma_db/                   # Vector database storage (persistent)
├── venv/                        # Python virtual environment
└── README.md                    # This file
```

## ⚙️ Configuration

Edit [config.py](config.py) to customize behavior:

```python
# Ollama settings
OLLAMA_BASE_URL = "http://localhost:11434"
EMBEDDING_MODEL = "nomic-embed-text"
LLM_MODEL = "qwen2.5:0.5b"

# RAG parameters
TOP_K_RESULTS = 5              # Number of context chunks to retrieve
MAX_CONTEXT_LENGTH = 2000      # Maximum context characters
RELEVANCE_THRESHOLD = 0.4      # Minimum relevance score

# API settings
API_HOST = "0.0.0.0"
API_PORT = 8000
```

## 📚 Knowledge Base

To add more knowledge:
1. Append content to `startup_knowledge.txt`
2. Run `python build_startup_kb.py` to rebuild the database
3. Restart the API

## 🔧 Troubleshooting

| Issue | Solution |
|-------|----------|
| Ollama connection error | Ensure Ollama is running: `ollama serve` |
| Model not found | Pull models: `ollama pull qwen2.5:0.5b && ollama pull nomic-embed-text` |
| ChromaDB errors | Delete `chroma_db/` folder and restart the API |
| Slow responses | Reduce `TOP_K_RESULTS` or `MAX_CONTEXT_LENGTH` in config.py |
| Services not initialized | Check `/health` endpoint; verify all dependencies installed |

## 📖 Documentation

- **[API Docs (Swagger)](#)** - Visit `http://localhost:8000/docs` when API is running
- **[ARCHITECTURE.md](ARCHITECTURE.md)** - Deep dive into system design and data flow
- **[QUICKSTART.md](QUICKSTART.md)** - Quick reference guide

## 🚀 Future Enhancements

- Multi-turn conversation support
- Document export (PDF, Markdown)
- Custom knowledge base upload
- Conversation history & context persistence
- Analytics dashboard
- Async processing with webhooks
