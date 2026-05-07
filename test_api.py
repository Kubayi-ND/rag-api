"""
Example API usage script - Demonstrates how to use the Startup Project Guide API
"""

import requests
import json
from time import sleep

BASE_URL = "http://localhost:8000"


def pretty_print(data):
    """Pretty print JSON data."""
    print(json.dumps(data, indent=2))


def test_health_check():
    """Test the health check endpoint."""
    print("\n" + "="*60)
    print("TEST 1: Health Check")
    print("="*60)
    
    response = requests.get(f"{BASE_URL}/health")
    pretty_print(response.json())
    return response.status_code == 200


def test_ask_question():
    """Test asking a startup question."""
    print("\n" + "="*60)
    print("TEST 2: Ask Startup Question")
    print("="*60)
    
    question = "How do I validate my startup idea?"
    print(f"\nQuestion: {question}\n")
    
    response = requests.post(
        f"{BASE_URL}/ask",
        json={"question": question}
    )
    
    data = response.json()
    print(f"Answer: {data['answer']}\n")
    print(f"Context sources ({len(data['context_used'])} chunks):")
    for i, context in enumerate(data['context_used'], 1):
        print(f"\n  [{i}] {context[:150]}...")
    
    return response.status_code == 200


def test_startup_plan():
    """Test generating a startup plan."""
    print("\n" + "="*60)
    print("TEST 3: Generate Startup Plan")
    print("="*60)
    
    idea = "An AI-powered platform that helps small businesses automate their customer service"
    print(f"\nIdea: {idea}\n")
    
    response = requests.post(
        f"{BASE_URL}/startup-plan",
        json={"idea_description": idea}
    )
    
    data = response.json()
    print("Generated Plan:\n")
    print(data['startup_plan'][:1000] + "...\n")
    
    return response.status_code == 200


def test_strategies():
    """Test generating strategies."""
    print("\n" + "="*60)
    print("TEST 4: Generate Strategies")
    print("="*60)
    
    topic = "Customer Acquisition for B2B SaaS"
    print(f"\nTopic: {topic}\n")
    
    response = requests.post(
        f"{BASE_URL}/strategies",
        json={"topic": topic}
    )
    
    data = response.json()
    print("Generated Strategies:\n")
    print(data['strategies'][:1000] + "...\n")
    
    return response.status_code == 200


def test_document_generation():
    """Test generating documents."""
    print("\n" + "="*60)
    print("TEST 5: Generate Document (Pitch Deck)")
    print("="*60)
    
    print("\nGenerating pitch deck for: AI Customer Service Platform\n")
    
    response = requests.post(
        f"{BASE_URL}/generate-document",
        json={
            "document_type": "pitch_deck",
            "topic": "AI Customer Service Platform for SMBs"
        }
    )
    
    data = response.json()
    print("Generated Pitch Deck:\n")
    print(data['content'][:1000] + "...\n")
    
    return response.status_code == 200


def test_batch_queries():
    """Test batch query processing."""
    print("\n" + "="*60)
    print("TEST 6: Batch Query Processing")
    print("="*60)
    
    questions = [
        {"question": "What is product-market fit?"},
        {"question": "How much should I raise in a seed round?"},
        {"question": "When should I hire my first employee?"}
    ]
    
    print(f"\nProcessing {len(questions)} questions...\n")
    
    response = requests.post(
        f"{BASE_URL}/batch-ask",
        json=questions
    )
    
    data = response.json()
    print(f"Successful: {data['successful']}/{data['total']}\n")
    
    for result in data['results']:
        if result['status'] == 'success':
            print(f"Q: {result['question']}")
            print(f"A: {result['answer'][:200]}...\n")
    
    return response.status_code == 200


def main():
    """Run all tests."""
    print("""
╔════════════════════════════════════════════════════════════════╗
║   Startup Project Guide API - Test Suite                       ║
╚════════════════════════════════════════════════════════════════╝
    """)
    
    # Check connection
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=2)
        if response.status_code != 200:
            print("✗ API not responding. Make sure to run: python main.py")
            return False
    except requests.exceptions.ConnectionError:
        print("✗ Could not connect to API at", BASE_URL)
        print("  Make sure to start the API with: python main.py")
        return False
    
    # Run tests
    tests = [
        test_health_check,
        test_ask_question,
        test_startup_plan,
        test_strategies,
        test_document_generation,
        test_batch_queries,
    ]
    
    passed = 0
    for test_func in tests:
        try:
            if test_func():
                passed += 1
            sleep(1)  # Be nice to the server
        except Exception as e:
            print(f"✗ Test failed with error: {e}")
    
    # Summary
    print("\n" + "="*60)
    print(f"RESULTS: {passed}/{len(tests)} tests passed")
    print("="*60)
    
    if passed == len(tests):
        print("✓ All tests passed! Your Startup Project Guide API is working!")
    else:
        print("⚠ Some tests failed. Check the output above for details.")
    
    return passed == len(tests)


if __name__ == "__main__":
    import sys
    success = main()
    sys.exit(0 if success else 1)
