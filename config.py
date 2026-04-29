"""Configuration settings for the Startup Guide RAG system."""

import os
from pathlib import Path

# Project paths
PROJECT_ROOT = Path(__file__).parent
CHROMA_DB_PATH = PROJECT_ROOT / "chroma_db"
KNOWLEDGE_BASE_PATH = PROJECT_ROOT / "startup_knowledge.txt"

# Ollama configuration
OLLAMA_BASE_URL = "http://localhost:11434"
EMBEDDING_MODEL = "nomic-embed-text"
LLM_MODEL = "qwen2.5:0.5b"

# ChromaDB configuration
COLLECTION_NAME = "startup_guide"

# RAG configuration
TOP_K_RESULTS = 5  # Number of context chunks to retrieve
MAX_CONTEXT_LENGTH = 2000  # Maximum characters of context to send
RELEVANCE_THRESHOLD = 0.4  # Minimum relevance score (0-1) to consider as KB match
ENRICHMENT_ENABLED = True  # Enable AI enrichment of matched context

# API configuration
API_HOST = "0.0.0.0"
API_PORT = 8000

# Full-stack development guide configuration
DEVELOPER_MENTOR_ROLE = "You are an experienced full-stack development mentor with expertise in frontend (React, Next.js), backend (FastAPI, Node.js/Express), database design, API architecture, security, deployment, and best practices for junior developers and AI automation engineers. Provide clear, practical guidance with code examples when relevant."

STARTUP_EXPERT_ROLE = "You are an expert startup advisor with deep knowledge of business strategy, fundraising, market dynamics, product development, and scaling. Provide practical, data-driven advice tailored to early-stage founders."
