"""Bulk-ingest a folder of documents into the company knowledge base.

Walks a directory, parses every supported file (PDF, DOCX, TXT, MD), chunks it,
and stores it directly in ChromaDB. Use this to seed the knowledge base from an
existing docs folder, a wiki export, or an onboarding handbook.

Usage:
    python ingest_folder.py ./company-docs
    python ingest_folder.py ./hr-policies --department hr --tags policy,handbook
"""

from __future__ import annotations

import argparse
import sys
import uuid
from pathlib import Path

from ingestion import SUPPORTED_EXTENSIONS, parse_and_chunk
from knowledge_base import KnowledgeBase


def main() -> int:
    parser = argparse.ArgumentParser(description="Bulk-ingest a docs folder.")
    parser.add_argument("folder", help="Path to the folder to ingest")
    parser.add_argument("--department", default=None, help="Department to tag docs with")
    parser.add_argument("--tags", default="", help="Comma-separated tags")
    parser.add_argument(
        "--recursive", action="store_true", help="Recurse into subfolders"
    )
    args = parser.parse_args()

    folder = Path(args.folder)
    if not folder.is_dir():
        print(f"Error: '{folder}' is not a directory", file=sys.stderr)
        return 1

    tags = [t.strip() for t in args.tags.split(",") if t.strip()]
    pattern = "**/*" if args.recursive else "*"
    files = [
        p
        for p in folder.glob(pattern)
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
    ]

    if not files:
        print(f"No supported files found in '{folder}'.")
        print(f"Supported types: {sorted(SUPPORTED_EXTENSIONS)}")
        return 0

    kb = KnowledgeBase()
    total_chunks = 0
    indexed = 0

    for path in files:
        try:
            parsed = parse_and_chunk(path.name, path.read_bytes())
            if not parsed.chunks:
                print(f"  skip (no text): {path.name}")
                continue
            count = kb.add_document(
                uuid.uuid4().hex,
                parsed.chunks,
                source=path.name,
                title=path.stem,
                department=args.department,
                tags=tags,
            )
            total_chunks += count
            indexed += 1
            print(f"  indexed: {path.name} ({count} chunks)")
        except Exception as exc:  # noqa: BLE001
            print(f"  error: {path.name}: {exc}", file=sys.stderr)

    print(f"\nDone. Indexed {indexed} document(s), {total_chunks} chunk(s).")
    print(f"Knowledge base now holds: {kb.stats()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
