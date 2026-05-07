#!/usr/bin/env python3
"""
Simple client example for streaming API.
Demonstrates the easiest way to use the streaming endpoints.
"""

import requests
import json
import sys


class RAGStreamingClient:
    """Simple client for RAG streaming API."""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
    
    def ask_stream(self, question: str):
        """Stream an answer to a question."""
        self._stream_request("/ask-stream", {"question": question})
    
    def startup_plan_stream(self, idea: str):
        """Stream a startup plan."""
        self._stream_request("/startup-plan-stream", {"idea_description": idea})
    
    def strategies_stream(self, topic: str):
        """Stream strategies."""
        self._stream_request("/strategies-stream", {"topic": topic})
    
    def document_stream(self, doc_type: str, topic: str):
        """Stream a document."""
        self._stream_request(
            "/generate-document-stream",
            {"document_type": doc_type, "topic": topic}
        )
    
    def _stream_request(self, endpoint: str, payload: dict):
        """Internal method to handle streaming requests."""
        url = f"{self.base_url}{endpoint}"
        
        try:
            response = requests.post(
                url,
                json=payload,
                stream=True,
                timeout=120
            )
            
            if response.status_code != 200:
                print(f"Error: HTTP {response.status_code}", file=sys.stderr)
                return
            
            # Process streaming response
            for line in response.iter_lines():
                if line:
                    try:
                        msg = json.loads(line)
                        
                        if msg['type'] == 'metadata':
                            # Show source information
                            data = msg['data']
                            print(f"\n[Source: {data.get('information_source', 'unknown')}]")
                            print(f"[Confidence: {data.get('context_analysis', {}).get('confidence', 'N/A')}%]\n")
                            
                        elif msg['type'] == 'content':
                            # Stream content directly
                            print(msg['data'], end='', flush=True)
                            
                        elif msg['type'] == 'done':
                            print("\n")
                            
                        elif msg['type'] == 'error':
                            print(f"\nError: {msg['data']}", file=sys.stderr)
                            
                    except json.JSONDecodeError:
                        pass
                        
        except requests.exceptions.ConnectionError:
            print("Error: Could not connect to API server", file=sys.stderr)
            print("Make sure to run: uvicorn main:app --reload", file=sys.stderr)
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)


def main():
    """Example usage."""
    client = RAGStreamingClient()
    
    # Example 1: Ask a question
    print("=== Example 1: Asking a Question ===\n")
    client.ask_stream("How do I validate product-market fit?")
    
    # Example 2: Generate strategies
    print("\n=== Example 2: Getting Strategies ===\n")
    client.strategies_stream("Customer acquisition for B2B SaaS")
    
    # Example 3: Generate startup plan
    print("\n=== Example 3: Generating Startup Plan ===\n")
    client.startup_plan_stream("An AI-powered meeting transcription service")


if __name__ == "__main__":
    main()
