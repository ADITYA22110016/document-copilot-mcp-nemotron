"""MCP server exposing document RAG tools over stdio.

Run standalone for debugging:
    python -m mcp_server.server
Or let app/mcp_client.py spawn it as a subprocess (the normal path — this is
how the Streamlit host actually talks to it, via the MCP stdio transport).
"""
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from mcp_server.ingestion import ingest_file
from mcp_server.vector_store import delete_document as _delete_document
from mcp_server.vector_store import list_documents as _list_documents
from mcp_server.vector_store import search as _search

mcp = FastMCP("Document RAG Server")


@mcp.tool()
def ingest_document(file_path: str) -> str:
    """Load a document (.pdf, .txt, .md), chunk it, and index it for semantic search.

    Args:
        file_path: Absolute path to the file on disk.
    """
    try:
        result = ingest_file(Path(file_path))
        return (
            f"Indexed '{result['source']}' as doc_id={result['doc_id']} "
            f"({result['chunks_indexed']} chunks)."
        )
    except Exception as e:
        return f"Error ingesting document: {e}"


@mcp.tool()
def search_documents(query: str, top_k: int = 5) -> str:
    """Semantic search over all indexed documents. Returns matching passages with sources.

    Args:
        query: Natural-language search query.
        top_k: Number of passages to return (default 5, max 10).
    """
    results = _search(query, top_k=min(top_k, 10))
    if not results:
        return "No indexed documents (or no matches). Ingest a document first."

    lines = []
    for r in results:
        lines.append(
            f"[source: {r.source} | chunk {r.chunk_index} | score {r.score:.3f}]\n{r.text}"
        )
    return "\n\n---\n\n".join(lines)


@mcp.tool()
def list_documents() -> str:
    """List all documents currently indexed in the vector store."""
    docs = _list_documents()
    if not docs:
        return "No documents indexed yet."
    return "\n".join(f"- {d['source']} (doc_id={d['doc_id']}, {d['chunk_count']} chunks)" for d in docs)


@mcp.tool()
def delete_document(doc_id: str) -> str:
    """Remove a document and all its chunks from the vector store.

    Args:
        doc_id: The document ID as returned by ingest_document or list_documents.
    """
    removed = _delete_document(doc_id)
    if removed == 0:
        return f"No chunks found for doc_id={doc_id}."
    return f"Removed {removed} chunks for doc_id={doc_id}."


if __name__ == "__main__":
    mcp.run()
