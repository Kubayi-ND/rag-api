"""Manages ChromaDB knowledge base for startup guidance."""

import chromadb
from chromadb.utils.embedding_functions.ollama_embedding_function import (
    OllamaEmbeddingFunction,
)
from config import CHROMA_DB_PATH, EMBEDDING_MODEL, OLLAMA_BASE_URL, COLLECTION_NAME, RELEVANCE_THRESHOLD


class KnowledgeBase:
    """Initialize and manage ChromaDB collection for startup knowledge."""

    def __init__(self):
        """Initialize ChromaDB client and collection."""
        self.client = chromadb.PersistentClient(path=str(CHROMA_DB_PATH))
        
        # Initialize Ollama embedding function
        self.embedding_function = OllamaEmbeddingFunction(
            model_name=EMBEDDING_MODEL,
            url=OLLAMA_BASE_URL,
        )
        
        # Get or create collection
        self.collection = self.client.get_or_create_collection(
            name=COLLECTION_NAME,
            embedding_function=self.embedding_function,
        )

    def add_documents(self, documents: list, ids: list = None, metadata: list = None):
        """
        Add documents to the knowledge base.
        
        Args:
            documents: List of text documents
            ids: List of unique IDs (auto-generated if not provided)
            metadata: List of metadata dictionaries
        """
        if not documents:
            return
        
        if ids is None:
            ids = [f"doc_{i}" for i in range(len(documents))]
        
        if metadata is None:
            metadata = [{"source": "startup_guide"} for _ in documents]
        
        self.collection.add(
            ids=ids,
            documents=documents,
            metadatas=metadata,
        )
        print(f"Added {len(documents)} documents to knowledge base")

    def query(self, query_text: str, n_results: int = 5) -> dict:
        """
        Query the knowledge base for relevant documents with relevance scoring.
        
        Args:
            query_text: The query text
            n_results: Number of results to return
            
        Returns:
            Dictionary with documents, distances, and metadata
        """
        results = self.collection.query(
            query_texts=[query_text],
            n_results=n_results,
            include=["documents", "distances", "metadatas"]
        )
        return results

    def query_with_relevance(self, query_text: str, n_results: int = 5, threshold: float = None) -> dict:
        """
        Query with explicit relevance scoring and filtering.
        
        Args:
            query_text: The query text
            n_results: Number of results to return
            threshold: Relevance threshold (0-1). Uses config default if None.
            
        Returns:
            Dictionary with:
            - documents: Retrieved document chunks
            - distances: Raw distance scores
            - relevance_scores: Normalized relevance (0-1, higher=more relevant)
            - is_relevant: Boolean indicating if matches exceed threshold
            - metadata: Document metadata
        """
        if threshold is None:
            threshold = RELEVANCE_THRESHOLD
        
        results = self.query(query_text, n_results)
        
        # Extract distances (ChromaDB uses cosine distance: 0=identical, 2=opposite)
        # Convert to relevance score: relevance = 1 - (distance / 2)
        distances = results.get("distances", [[]])[0]
        relevance_scores = [max(0, 1 - (d / 2)) for d in distances]
        
        # Check if any result exceeds threshold
        is_relevant = any(score >= threshold for score in relevance_scores)
        
        return {
            "documents": results.get("documents", [[]])[0],
            "distances": distances,
            "relevance_scores": relevance_scores,
            "is_relevant": is_relevant,
            "metadata": results.get("metadatas", [[]])[0],
            "threshold": threshold,
            "matched_count": sum(1 for score in relevance_scores if score >= threshold)
        }

    def clear_collection(self):
        """Clear all documents from the collection."""
        # Delete the collection and recreate it
        self.client.delete_collection(name=COLLECTION_NAME)
        self.collection = self.client.get_or_create_collection(
            name=COLLECTION_NAME,
            embedding_function=self.embedding_function,
        )
        print("Collection cleared")


def initialize_knowledge_base(knowledge_file_path: str):
    """
    Initialize knowledge base from a text file.
    
    Args:
        knowledge_file_path: Path to the knowledge base file
    """
    kb = KnowledgeBase()
    
    # Read and split knowledge file by paragraphs
    with open(knowledge_file_path, "r", encoding="utf-8") as f:
        text = f.read()
    
    # Split by double newlines (paragraphs)
    chunks = [chunk.strip() for chunk in text.split("\n\n") if chunk.strip()]
    
    # Add to knowledge base
    kb.add_documents(chunks)
    
    return kb
