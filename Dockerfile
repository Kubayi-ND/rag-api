FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install dependencies first for better layer caching.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code.
COPY . .

# Persisted vector store lives here; mount a volume in production.
RUN mkdir -p /app/chroma_db

EXPOSE 8000

# Default Ollama host is the docker-compose service name. Override via env.
ENV OLLAMA_BASE_URL=http://ollama:11434 \
    CHROMA_DB_PATH=/app/chroma_db

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
