#!/usr/bin/env python3
"""
Test script for streaming endpoints.
Run this to verify streaming functionality is working correctly.
"""

import requests
import json
import sys
from typing import Generator

def stream_test(endpoint: str, payload: dict) -> Generator[dict, None, None]:
    """
    Test a streaming endpoint.
    
    Args:
        endpoint: The endpoint to test (e.g., '/ask-stream')
        payload: The request payload
        
    Yields:
        Parsed JSON messages from the stream
    """
    url = f"http://localhost:8000{endpoint}"
    print(f"\n{'='*60}")
    print(f"Testing: {endpoint}")
    print(f"Payload: {json.dumps(payload, indent=2)}")
    print(f"{'='*60}\n")
    
    try:
        response = requests.post(
            url,
            json=payload,
            stream=True,
            timeout=60
        )
        
        if response.status_code != 200:
            print(f"❌ Error: HTTP {response.status_code}")
            print(response.text)
            return
        
        metadata_received = False
        content_received = False
        chunk_count = 0
        
        for line in response.iter_lines():
            if line:
                try:
                    msg = json.loads(line)
                    
                    if msg['type'] == 'metadata':
                        metadata_received = True
                        print(f"✓ Metadata received:")
                        print(f"  - Source: {msg['data'].get('information_source', 'unknown')}")
                        print(f"  - Confidence: {msg['data'].get('context_analysis', {}).get('confidence', 'N/A')}")
                        print(f"  - Source Note: {msg['data'].get('source_note', 'N/A')[:80]}...")
                        print()
                        
                    elif msg['type'] == 'content':
                        content_received = True
                        chunk_count += 1
                        # Print content without newline for live effect
                        print(msg['data'], end='', flush=True)
                        
                    elif msg['type'] == 'done':
                        print("\n\n✓ Stream completed successfully!")
                        
                    elif msg['type'] == 'error':
                        print(f"\n❌ Error in stream: {msg['data']}")
                        
                except json.JSONDecodeError as e:
                    print(f"Failed to parse JSON: {line}")
                    
        print(f"\nStatistics:")
        print(f"  - Metadata received: {'✓' if metadata_received else '✗'}")
        print(f"  - Content chunks: {chunk_count}")
        print(f"  - Stream completed: ✓")
        
    except requests.exceptions.ConnectionError:
        print("❌ Connection error - Is the API server running?")
        print("   Run: uvicorn main:app --reload")
    except requests.exceptions.Timeout:
        print("❌ Request timeout - Model may be slow")
    except Exception as e:
        print(f"❌ Error: {e}")


def main():
    """Run all streaming tests."""
    print("\n" + "="*60)
    print("RAG API Streaming Endpoint Tests")
    print("="*60)
    
    tests = [
        ("/ask-stream", {
            "question": "What is the best way to validate product-market fit?"
        }),
        ("/startup-plan-stream", {
            "idea_description": "An AI-powered project management tool for remote teams"
        }),
        ("/strategies-stream", {
            "topic": "Customer acquisition strategies for B2B SaaS"
        }),
        ("/generate-document-stream", {
            "document_type": "pitch_deck",
            "topic": "AI-powered data analytics platform"
        }),
    ]
    
    for endpoint, payload in tests:
        stream_test(endpoint, payload)
        input("\nPress Enter to continue to next test...")
    
    print("\n" + "="*60)
    print("All tests completed!")
    print("="*60 + "\n")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nTests interrupted by user.")
        sys.exit(0)
