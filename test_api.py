"""Smoke tests for the Company Knowledge Base API.

Runs in-process against the FastAPI app using TestClient. Document ingestion,
search, ask, and chat require a running Ollama with the configured models; those
tests are skipped automatically when Ollama is unreachable.

Run:  python test_api.py
"""

from __future__ import annotations

import logging

logging.disable(logging.CRITICAL)

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402

SAMPLE = {
    "title": "Remote Work Policy",
    "content": (
        "Employees may work remotely up to three days per week with manager "
        "approval. Core collaboration hours are 10:00 AM to 3:00 PM. Equipment "
        "for home offices is provided on request through the IT portal."
    ),
    "department": "people",
    "tags": ["policy", "remote"],
}


def _ollama_up(client: TestClient) -> bool:
    return client.get("/ready").status_code == 200


def run_tests() -> int:
    failures = 0

    def check(name: str, condition: bool) -> None:
        nonlocal failures
        if not condition:
            failures += 1
        print(f"[{'PASS' if condition else 'FAIL'}] {name}")

    with TestClient(main.app) as client:
        # Always-on checks (no Ollama required).
        r = client.get("/")
        check("root returns endpoints", r.status_code == 200 and "endpoints" in r.json())

        r = client.get("/health")
        check("health is healthy", r.json().get("status") == "healthy")

        r = client.post("/ask", json={})
        check("ask validates input", r.status_code == 422)

        if not _ollama_up(client):
            print("\nOllama not reachable - skipping retrieval tests.")
            return failures

        # Ingestion + retrieval (requires Ollama).
        r = client.post("/documents/text", json=SAMPLE)
        check("ingest text document", r.status_code == 200 and r.json()["chunk_count"] >= 1)
        doc_id = r.json()["document_id"]

        r = client.post("/search", json={"query": "can I work from home?"})
        check("search returns hits", r.status_code == 200 and r.json()["count"] >= 1)

        r = client.post("/ask", json={"question": "How many days can I work remotely?"})
        j = r.json()
        check("ask is grounded with citations", j["grounded"] and len(j["citations"]) >= 1)

        r = client.post(
            "/chat",
            json={"messages": [{"role": "user", "content": "What are the core hours?"}]},
        )
        check("chat responds", r.status_code == 200 and bool(r.json()["answer"]))

        r = client.get("/documents")
        check("list documents", any(d["document_id"] == doc_id for d in r.json()))

        r = client.delete(f"/documents/{doc_id}")
        check("delete document", r.status_code == 200 and r.json()["deleted_chunks"] >= 1)

    print(f"\n{'All checks passed.' if failures == 0 else f'{failures} check(s) failed.'}")
    return failures


if __name__ == "__main__":
    raise SystemExit(1 if run_tests() else 0)
