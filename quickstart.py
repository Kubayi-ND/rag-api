#!/usr/bin/env python3
"""
Quick start script for the Startup Project Guide RAG API.
Run this script to set up and test the system.
"""

import subprocess
import sys
import time
from pathlib import Path


def run_command(cmd, description):
    """Run a command and report status."""
    print(f"\n{'='*60}")
    print(f"[→] {description}")
    print(f"{'='*60}")
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        if result.returncode != 0:
            print(f"✗ Error: {result.stderr}")
            return False
        print(result.stdout)
        return True
    except Exception as e:
        print(f"✗ Exception: {e}")
        return False


def main():
    """Run setup and initialization steps."""
    print("""
╔════════════════════════════════════════════════════════════════╗
║   Startup Project Guide RAG API - Quick Start                  ║
║   Powered by: FastAPI + ChromaDB + Ollama                      ║
╚════════════════════════════════════════════════════════════════╝
    """)
    
    # Check prerequisites
    print("\n[1/5] Checking prerequisites...")
    
    # Check Python
    if sys.version_info < (3, 8):
        print("✗ Python 3.8+ required")
        return False
    print("✓ Python version OK")
    
    # Check if venv exists
    venv_path = Path("venv")
    if not venv_path.exists():
        print("✗ Virtual environment not found")
        print("  Create with: python -m venv venv")
        return False
    print("✓ Virtual environment exists")
    
    # Check if Ollama is running
    print("\n[2/5] Checking Ollama connection...")
    check_ollama = """python -c "import requests; requests.get('http://localhost:11434/api/tags')" """
    try:
        import requests
        requests.get("http://localhost:11434/api/tags", timeout=2)
        print("✓ Ollama is running")
    except:
        print("✗ Ollama is not running")
        print("  Start Ollama with: ollama serve")
        print("  Then run this script again")
        return False
    
    # Check if required models are installed
    print("\n[3/5] Checking Ollama models...")
    try:
        response = requests.get("http://localhost:11434/api/tags", timeout=2).json()
        models = [m["name"] for m in response.get("models", [])]
        
        required_models = ["qwen2.5:0.5b", "nomic-embed-text"]
        missing = [m for m in required_models if not any(m in model for model in models)]
        
        if missing:
            print(f"✗ Missing models: {', '.join(missing)}")
            print("  Install with:")
            for model in missing:
                print(f"    ollama pull {model}")
            return False
        print(f"✓ All required models found: {', '.join(required_models)}")
    except Exception as e:
        print(f"✗ Could not check models: {e}")
        return False
    
    # Install/update dependencies
    print("\n[4/5] Installing dependencies...")
    if not run_command(f"{sys.executable} -m pip install -r requirements.txt -q", "Installing Python packages"):
        return False
    print("✓ Dependencies installed")
    
    # Initialize knowledge base
    print("\n[5/5] Building knowledge base...")
    if not run_command(f"{sys.executable} build_knowledge_base.py", "Building startup knowledge base"):
        # Don't fail, just warn
        print("⚠ Warning: Could not build knowledge base automatically")
    
    # Ready to launch
    print("\n" + "="*60)
    print("✓ Setup complete!")
    print("="*60)
    print("\nNext steps:")
    print("1. Start the API server:")
    print("   python main.py")
    print("\n2. In another terminal, test the API:")
    print("   curl -X POST http://localhost:8000/ask \\")
    print("     -H 'Content-Type: application/json' \\")
    print("     -d '{\"question\": \"What is product-market fit?\"}'")
    print("\n3. Visit API documentation:")
    print("   http://localhost:8000/docs")
    print("\n" + "="*60)
    
    return True


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
