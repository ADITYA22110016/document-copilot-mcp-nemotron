"""Seed a demo document on startup if the vector store is empty.

Render's free tier wipes disk on redeploy/cold restart, so without this a
freshly (re)started deployment would greet visitors with an empty document
list and nothing to ask about.
"""
from app.mcp_client import MCPClient, parse_document_list
from config import settings

DEMO_DOC_NAME = "about_this_project.md"

DEMO_DOC_TEXT = """# Document Copilot

Document Copilot is a RAG assistant built around a real Model Context Protocol
(MCP) client-server architecture. A FastAPI backend (this service) spawns an
MCP server as a subprocess and talks to it over the MCP stdio protocol using a
genuine ClientSession — the same way Claude Desktop or any other MCP host
would, rather than importing the server's functions directly into the API layer.

The MCP server exposes four tools: ingest_document, search_documents,
list_documents, and delete_document. It chunks uploaded documents, embeds them,
and stores them in a Chroma vector database.

The conversational agent is powered by NVIDIA Nemotron, called through the
NVIDIA NIM API. The agent runs a hand-rolled ReAct-style loop: it decides for
itself when it needs to call search_documents, inspects the results, and only
then generates a final answer with citations — the loop is implemented by
hand rather than relying on the OpenAI SDK's built-in function-calling
parameter, so the control flow stays fully inspectable.

This demo document exists so a fresh deployment always has something to
answer questions about. Try asking: "What tools does the MCP server expose?"
or "How does the agent decide when to search?"
"""


def ensure_seeded(mcp: MCPClient) -> None:
    raw = mcp.call_tool("list_documents", {})
    if parse_document_list(raw):
        return  # already has documents, nothing to do

    demo_path = settings.uploads_path / DEMO_DOC_NAME
    demo_path.write_text(DEMO_DOC_TEXT, encoding="utf-8")
    mcp.call_tool("ingest_document", {"file_path": str(demo_path)})
