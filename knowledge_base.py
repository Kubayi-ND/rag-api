"""ChromaDB-backed knowledge base with document-level management.

Each source document is split into chunks. Every chunk is stored with metadata
(document id, source filename, title, department, tags, position) so that
answers can be cited back to their origin and documents can be listed, filtered,
and deleted as a unit.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

import chromadb
from chromadb.utils.embedding_functions.ollama_embedding_function import (
    OllamaEmbeddingFunction,
)

from config import settings

logger = logging.getLogger(__name__)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _chunk_id(document_id: str, index: int) -> str:
    return f"{document_id}::chunk::{index}"


def _relevance_from_distance(distance: float) -> float:
    """Convert a cosine distance (0=identical, 2=opposite) to a 0-1 score."""
    return max(0.0, 1.0 - (distance / 2.0))


class KnowledgeBase:
    """Manage the company knowledge collection in ChromaDB."""

    def __init__(self) -> None:
        self.client = chromadb.PersistentClient(path=settings.chroma_db_path)
        self.embedding_function = OllamaEmbeddingFunction(
            model_name=settings.embedding_model,
            url=settings.ollama_base_url,
        )
        self.collection = self.client.get_or_create_collection(
            name=settings.collection_name,
            embedding_function=self.embedding_function,
            metadata={"hnsw:space": "cosine"},
        )

    # ------------------------------------------------------------------ writes

    def add_document(
        self,
        document_id: str,
        chunks: list[str],
        *,
        source: str,
        title: str | None = None,
        department: str | None = None,
        tags: list[str] | None = None,
        extra_metadata: dict[str, Any] | None = None,
    ) -> int:
        """Add a document's chunks to the collection.

        If a document with the same id already exists, it is replaced.

        Returns:
            Number of chunks stored.
        """
        if not chunks:
            return 0

        # Replace any existing version of this document first.
        self.delete_document(document_id)

        created_at = _now_iso()
        tags_str = ",".join(t.strip() for t in (tags or []) if t.strip())
        base_meta = {
            "document_id": document_id,
            "source": source,
            "title": title or source,
            "department": (department or "general").strip().lower(),
            "tags": tags_str,
            "created_at": created_at,
        }
        if extra_metadata:
            base_meta.update(extra_metadata)

        ids = [_chunk_id(document_id, i) for i in range(len(chunks))]
        metadatas = [
            {**base_meta, "chunk_index": i, "chunk_count": len(chunks)}
            for i in range(len(chunks))
        ]

        self.collection.add(ids=ids, documents=chunks, metadatas=metadatas)
        logger.info("Stored %d chunks for document %s", len(chunks), document_id)
        return len(chunks)

    def delete_document(self, document_id: str) -> int:
        """Delete all chunks belonging to a document.

        Returns:
            Number of chunks deleted.
        """
        existing = self.collection.get(where={"document_id": document_id})
        ids = existing.get("ids", [])
        if ids:
            self.collection.delete(ids=ids)
            logger.info("Deleted %d chunks for document %s", len(ids), document_id)
        return len(ids)

    def clear(self) -> None:
        """Remove every document from the collection."""
        self.client.delete_collection(name=settings.collection_name)
        self.collection = self.client.get_or_create_collection(
            name=settings.collection_name,
            embedding_function=self.embedding_function,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info("Knowledge base cleared")

    # ------------------------------------------------------------------ reads

    def search(
        self,
        query_text: str,
        n_results: int | None = None,
        department: str | None = None,
        threshold: float | None = None,
    ) -> dict[str, Any]:
        """Semantic search with relevance scoring and optional department filter.

        Returns a dict with:
            hits: list of {text, source, title, document_id, department,
                           chunk_index, relevance}
            is_relevant: whether any hit exceeds the relevance threshold
            top_relevance: best relevance score (0 if no hits)
        """
        n_results = n_results or settings.top_k_results
        threshold = threshold if threshold is not None else settings.relevance_threshold

        where = None
        if department:
            where = {"department": department.strip().lower()}

        results = self.collection.query(
            query_texts=[query_text],
            n_results=n_results,
            where=where,
            include=["documents", "distances", "metadatas"],
        )

        documents = (results.get("documents") or [[]])[0]
        distances = (results.get("distances") or [[]])[0]
        metadatas = (results.get("metadatas") or [[]])[0]

        hits: list[dict[str, Any]] = []
        for doc, dist, meta in zip(documents, distances, metadatas):
            meta = meta or {}
            hits.append(
                {
                    "text": doc,
                    "relevance": round(_relevance_from_distance(dist), 4),
                    "document_id": meta.get("document_id"),
                    "source": meta.get("source"),
                    "title": meta.get("title"),
                    "department": meta.get("department"),
                    "chunk_index": meta.get("chunk_index"),
                }
            )

        top_relevance = hits[0]["relevance"] if hits else 0.0
        is_relevant = any(h["relevance"] >= threshold for h in hits)

        return {
            "hits": hits,
            "is_relevant": is_relevant,
            "top_relevance": top_relevance,
            "threshold": threshold,
        }

    def list_documents(self) -> list[dict[str, Any]]:
        """Return one entry per source document with aggregate metadata."""
        result = self.collection.get(include=["metadatas"])
        metadatas = result.get("metadatas") or []

        docs: dict[str, dict[str, Any]] = {}
        for meta in metadatas:
            meta = meta or {}
            doc_id = meta.get("document_id")
            if not doc_id:
                continue
            if doc_id not in docs:
                docs[doc_id] = {
                    "document_id": doc_id,
                    "source": meta.get("source"),
                    "title": meta.get("title"),
                    "department": meta.get("department"),
                    "tags": [t for t in (meta.get("tags") or "").split(",") if t],
                    "created_at": meta.get("created_at"),
                    "chunk_count": 0,
                }
            docs[doc_id]["chunk_count"] += 1

        return sorted(
            docs.values(), key=lambda d: d.get("created_at") or "", reverse=True
        )

    def get_document(self, document_id: str) -> dict[str, Any] | None:
        """Return metadata for a single document, or None if not found."""
        result = self.collection.get(
            where={"document_id": document_id}, include=["metadatas"]
        )
        metadatas = result.get("metadatas") or []
        if not metadatas:
            return None
        meta = metadatas[0] or {}
        return {
            "document_id": document_id,
            "source": meta.get("source"),
            "title": meta.get("title"),
            "department": meta.get("department"),
            "tags": [t for t in (meta.get("tags") or "").split(",") if t],
            "created_at": meta.get("created_at"),
            "chunk_count": len(metadatas),
        }

    def stats(self) -> dict[str, int]:
        """Return document and chunk counts."""
        total_chunks = self.collection.count()
        documents = self.list_documents()
        return {
            "documents": len(documents),
            "chunks": total_chunks,
        }
