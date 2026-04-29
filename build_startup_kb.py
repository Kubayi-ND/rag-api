"""Script to build and initialize the startup knowledge base."""

from knowledge_base import initialize_knowledge_base
from config import KNOWLEDGE_BASE_PATH


def main():
    """Initialize the knowledge base from the startup knowledge file."""
    print(f"Building startup knowledge base from {KNOWLEDGE_BASE_PATH}...")
    
    try:
        kb = initialize_knowledge_base(str(KNOWLEDGE_BASE_PATH))
        print("✓ Startup knowledge base built successfully!")
        
        # Test retrieval
        test_queries = [
            "What is product-market fit?",
            "How do I raise funding?",
            "What metrics matter for startups?"
        ]
        
        print("\nTesting knowledge base retrieval:")
        for query in test_queries:
            results = kb.query(query, n_results=2)
            print(f"\nQuery: {query}")
            print(f"Found {len(results['documents'][0])} relevant chunks")
            print(f"First chunk preview: {results['documents'][0][0][:100]}...")
        
        print("\n✓ Knowledge base is ready!")
        
    except Exception as e:
        print(f"✗ Error building knowledge base: {e}")
        raise


if __name__ == "__main__":
    main()
