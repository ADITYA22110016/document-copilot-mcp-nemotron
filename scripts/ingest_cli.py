#!/usr/bin/env python
"""Bulk-ingest documents from the command line, without launching Streamlit.

Usage:
    python scripts/ingest_cli.py path/to/doc1.pdf path/to/doc2.md
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp_server.ingestion import ingest_file  # noqa: E402


def main(paths: list[str]) -> None:
    if not paths:
        print(__doc__)
        raise SystemExit(1)

    for raw_path in paths:
        path = Path(raw_path)
        try:
            result = ingest_file(path)
            print(f"✓ {result['source']}: {result['chunks_indexed']} chunks (doc_id={result['doc_id']})")
        except Exception as e:
            print(f"✗ {path}: {e}")


if __name__ == "__main__":
    main(sys.argv[1:])
