# Startup Project Guide RAG API - QUICKSTART

## 🚀 Get Started in 3 Minutes

This guide assumes you have Ollama running locally with the required models.

### Step 1: Check Prerequisites
```bash
# Make sure Ollama is running
curl.exe http://localhost:11434

# In another terminal, check models are installed
ollama list
# Should show: qwen2.5:0.5b and nomic-embed-text

# If missing, pull them:
ollama pull qwen2.5:0.5b
ollama pull nomic-embed-text
```

### Step 2: Activate Environment & Install Dependencies
```bash
# Activate virtual environment
cd rag-api
venv/Scripts/activate  # Windows
# or
source venv/bin/activate  # Mac/Linux

# Install dependencies
pip install -r requirements.txt
```

### Step 3: Build Knowledge Base
```bash
# Build startup knowledge base
python build_knowledge_base.py
# Select option 1 when prompted
```

### Step 4: Start the API
```bash
python main.py
```

You'll see:
```
INFO:     Uvicorn running on http://0.0.0.0:8000
Services initialized successfully
```

### Step 5: Test It Out
In another terminal:
```bash
# Test 1: Health check
curl http://localhost:8000/health

# Test 2: Ask a question
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "What is product-market fit?"}'

# Test 3: Generate startup plan
curl -X POST http://localhost:8000/startup-plan \
  -H "Content-Type: application/json" \
  -d '{"idea_description": "An AI-powered customer service platform for SMBs"}'
```

### Or Run the Test Suite
```bash
python test_api.py
```

## 📚 API Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/health` | GET | Check system status |
| `/ask` | POST | Answer startup questions |


## 📊 Data Flow

```
Your Question/Idea
         ↓
    FastAPI Endpoint
         ↓
    Query ChromaDB (Vector Search)
         ↓
    Retrieved Context (Top 3 chunks)
         ↓
    Augmented Prompt
         ↓
    Ollama LLM (qwen2.5:0.5b)
         ↓
    Generated Response
         ↓
    JSON Response with Sources
```

## 🔧 Troubleshooting

### Connection refused
- Make sure Ollama is running: `ollama serve`
- Check it's at http://localhost:11434

### Model not found error
- Pull models: `ollama pull qwen2.5:0.5b && ollama pull nomic-embed-text`

### Slow responses
- Check your system RAM (8GB+ recommended)
- First request may take longer while model loads

### Empty knowledge base
- Run: `python build_knowledge_base.py`
- Select option 1 for startup knowledge base

## 📖 Interactive Documentation

Visit `http://localhost:8000/docs` in your browser for Swagger UI with:
- All endpoints documented
- Try-it-out functionality
- Request/response examples
- Auto-generated client code

## 🎓 Learn More

See [README.md](README.md) for:
- Detailed architecture documentation
- Configuration options
- Knowledge base customization
- Performance tuning
- Advanced usage patterns

## ✅ You're Ready!

Your Startup Project Guide RAG API is now running. Start asking questions and generating startup documents!

**Happy founding! 🚀**
