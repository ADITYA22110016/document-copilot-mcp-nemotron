"""FastAPI backend: REST endpoints for document management, WebSocket for
streaming chat. Reuses the same MCPClient (app/mcp_client.py) that the
Streamlit app uses — one MCP host implementation, two frontends.
"""
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.mcp_client import MCPClient, parse_document_list
from backend.nemotron_async import AsyncNemotronClient
from backend.seed import ensure_seeded
from backend.streaming_agent import run_streaming
from config import settings

SUPPORTED_SUFFIXES = (".pdf", ".txt", ".md")


@asynccontextmanager
async def lifespan(app: FastAPI):
    mcp = await asyncio.to_thread(MCPClient)
    await asyncio.to_thread(ensure_seeded, mcp)
    app.state.mcp = mcp
    app.state.tools = mcp.list_tools()
    app.state.llm = AsyncNemotronClient()
    yield
    await asyncio.to_thread(mcp.close)


app = FastAPI(title="Document Copilot API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.get("/api/documents")
async def list_documents(request: Request):
    raw = await asyncio.to_thread(request.app.state.mcp.call_tool, "list_documents", {})
    return {"documents": parse_document_list(raw)}


@app.post("/api/documents")
async def upload_document(request: Request, file: UploadFile):
    if not file.filename or not file.filename.lower().endswith(SUPPORTED_SUFFIXES):
        raise HTTPException(400, f"Only {SUPPORTED_SUFFIXES} files are supported.")

    dest = settings.uploads_path / file.filename
    dest.write_bytes(await file.read())

    result = await asyncio.to_thread(
        request.app.state.mcp.call_tool, "ingest_document", {"file_path": str(dest)}
    )
    if result.startswith("Error"):
        raise HTTPException(400, result)
    return {"message": result}


@app.delete("/api/documents/{doc_id}")
async def delete_document(doc_id: str, request: Request):
    result = await asyncio.to_thread(
        request.app.state.mcp.call_tool, "delete_document", {"doc_id": doc_id}
    )
    return {"message": result}


@app.websocket("/ws/chat")
async def chat_ws(websocket: WebSocket):
    await websocket.accept()
    state = websocket.app.state
    try:
        while True:
            payload = await websocket.receive_json()
            content = (payload.get("content") or "").strip()
            history = payload.get("history") or []
            if not content:
                continue
            try:
                async for event in run_streaming(
                    mcp=state.mcp,
                    llm=state.llm,
                    tools=state.tools,
                    user_message=content,
                    history=history,
                ):
                    await websocket.send_json(event)
            except Exception as e:
                await websocket.send_json({"type": "error", "message": str(e)})
    except WebSocketDisconnect:
        pass
