# Document Copilot — RAG over MCP with NVIDIA Nemotron

An LLM (NVIDIA Nemotron) drives a real **Model Context Protocol (MCP)**
tool-calling loop against a locally-hosted RAG server to answer questions
about your documents — not a shortcut that just imports Python functions
into the UI.

Upload a PDF/Markdown/text file, ask a question, and watch the agent decide
for itself when to call `search_documents`, inspect what came back, and
answer with citations.

The repo ships **two frontends on the same MCP core**:

| | Stack | Purpose |
|---|---|---|
| **v2 (this one)** | React + TypeScript + Three.js, FastAPI backend, streamed WebSocket chat | The production-style build |
| v1 | Streamlit | The original MVP that validated the MCP architecture |

![Document Copilot answering a question with a visible MCP tool call and citation](assets/screenshot.png)

## Why this is a real MCP integration, not a demo of the name

A lot of "MCP" sample apps spawn an MCP server file but then have their UI
import the underlying functions directly — the server never actually gets
talked to. This app doesn't do that:

- `mcp_server/server.py` is a standalone [FastMCP](https://github.com/modelcontextprotocol/python-sdk)
  server exposing four tools (`ingest_document`, `search_documents`,
  `list_documents`, `delete_document`) over stdio.
- `app/mcp_client.py` is the **host-side** client, shared by both frontends:
  it spawns that server as a subprocess and drives it through a genuine
  `ClientSession` — tool discovery via `list_tools()`, invocation via
  `call_tool()` — exactly like Claude Desktop or any other MCP host would.
- The agent loop only ever sees tools the server advertised; it has no other
  way to reach the vector store.

## Architecture (v2: React + FastAPI)

```mermaid
flowchart LR
    subgraph Browser["React + Three.js"]
        UI[Chat UI + 3D trace visualization]
        WS[WebSocket client]
    end

    subgraph Backend["FastAPI (MCP Host)"]
        API[REST: /api/documents]
        Agent[Streaming ReAct loop]
        Client[MCP Client<br/>ClientSession over stdio]
    end

    subgraph Server["mcp_server (subprocess)"]
        Tools[FastMCP tools:<br/>ingest_document · search_documents<br/>list_documents · delete_document]
        Embed[Embeddings: local or NVIDIA API]
        Chroma[(Chroma vector store)]
    end

    Nemotron[NVIDIA Nemotron<br/>NIM API]

    UI <-- "WS: tool_call / tool_result / answer_chunk*" --> WS
    WS <--> Agent
    UI -- "upload / list / delete" --> API
    API --> Client
    Agent -- "decide + call tool" --> Client
    Client -- "MCP / JSON-RPC over stdio" --> Tools
    Tools --> Embed --> Chroma
    Agent -- "reason / stream answer" --> Nemotron
```

**Design decisions worth knowing about:**

- **Hand-rolled ReAct loop, not SDK function-calling.** The agent
  (`app/agent.py` for Streamlit, `backend/streaming_agent.py` for the
  FastAPI backend) prompts Nemotron to reply with strict JSON and parses it
  itself, rather than relying on the OpenAI SDK's `tools=` parameter. That
  keeps the control flow inspectable and portable across any
  chat-completions model, regardless of native tool-calling support.
- **Two-phase streaming.** Streaming *and* strict JSON tool-calls don't mix
  well — you can't cleanly stream a partial JSON object. So the backend
  splits the loop: a fast non-streamed "decide" phase (JSON: call a tool, or
  `ready_to_answer`), then a streamed free-text "answer" phase once the model
  has what it needs. Only the phase that's actually free text gets streamed
  to the browser over the WebSocket.
- **A guardrail, not just a prompt.** Early testing showed the model would
  sometimes skip straight to `ready_to_answer` without searching and then
  hallucinate citations — "always search first" as plain instruction text
  wasn't reliable. The fix is programmatic: `ready_to_answer` is rejected
  until a real `search_documents` call has happened in that turn, with the
  model nudged to try again (bounded by `max_agent_steps`, so it can't loop
  forever). See `test_forces_search_before_answering` in
  `tests/test_streaming_agent.py` — a regression test for exactly this.
- **Switchable embedding backend.** Retrieval runs on every chunk of every
  document, so local dev uses a local `sentence-transformers` model (free,
  offline, fast — and what the Streamlit app always uses). The *deployed*
  FastAPI backend instead calls NVIDIA's hosted embedding API
  (`EMBEDDING_BACKEND=nvidia`) — same key already used for Nemotron chat —
  so the deployed container never bundles `torch`, which meaningfully cuts
  image size, build time, and cold-start latency on a free-tier host.
- **The MCP subprocess doesn't automatically inherit your environment.**
  The MCP SDK's `stdio_client` only passes a hardcoded safe-list of env vars
  (`PATH`, `HOME`, etc.) to the spawned server subprocess, not the parent's
  full environment. Locally this is invisible because the subprocess falls
  back to reading `.env` from disk directly — but on a deploy target with no
  `.env` file (env vars set at the platform level instead), every tool call
  would silently fail. `MCPClient._connect()` explicitly passes
  `env=os.environ.copy()` to fix this — found by actually spinning up a
  Render-like environment locally and testing it, not by inspection.
- **The 3D visual is driven by real events, not decorative.** The Three.js
  scene (`frontend/src/components/Hero3D.tsx`) shows three nodes — host,
  MCP server, Nemotron — connected by lines. A particle travels the
  Host→Server edge exactly when a real `tool_call` WebSocket event arrives;
  there's no fake/scripted animation loop behind it.

## Features

- 📄 Ingest PDF / Markdown / plain-text documents
- 🔍 Semantic search via Chroma (local or NVIDIA-hosted embeddings)
- 🤖 Agentic Q&A — the model decides when it needs to search vs. answer directly
- 🔗 Inline source citations
- 🧵 Visible agent trace — expand any answer to see exactly which tools were called and what they returned
- ⚡ Streamed answers over WebSocket, with a Three.js visualization of the live tool-call flow (v2)
- 🗑️ Delete individual documents from the sidebar
- ✅ Unit + integration tests, CI on every push, Dockerized

## Getting started

### 1. Clone and configure

```bash
git clone <your-fork-url>
cd mcp-rag-assistant
cp .env.example .env
# edit .env and add your NVIDIA_API_KEY (free key: https://build.nvidia.com)
```

### 2a. Run the v2 app (React + FastAPI)

```bash
make install
source .venv/bin/activate
uvicorn backend.main:app --reload   # backend on :8000

cd frontend
npm install
npm run dev                          # frontend on :5173, proxies /api and /ws to :8000
```

Open http://localhost:5173.

### 2b. Run the v1 app (Streamlit)

```bash
make install
source .venv/bin/activate
make run
```

Open http://localhost:8501.

### Docker (Streamlit app)

```bash
docker compose up --build
```

### Running the MCP server standalone (e.g. to debug with the MCP Inspector)

```bash
make server
```

## Deploying the v2 app

**Backend → [Render](https://render.com):**
1. New Blueprint → point at this repo → it picks up `render.yaml`.
2. Set the `NVIDIA_API_KEY` secret in the Render dashboard (not in git).
3. After the frontend is deployed, update `CORS_ORIGINS` in `render.yaml` (or the dashboard) to the Vercel URL.

**Frontend → [Vercel](https://vercel.com):**
1. New Project → root directory `frontend/` → framework preset "Vite" (auto-detected).
2. Set env var `VITE_API_BASE_URL` to your Render backend's URL (e.g. `https://document-copilot-api.onrender.com`).

Render's free tier spins down when idle and has an ephemeral filesystem —
`backend/seed.py` re-seeds a demo document on startup so a cold-started
deploy always has something to answer questions about, even if previously
uploaded documents were lost.

## Testing

```bash
make test   # pytest — chunking, vector store, ingestion, agent parsing, streaming agent, backend routes
make lint   # ruff (Python) / npm run lint (frontend, oxlint)
```

Vector-store tests use a deterministic hash-based fake embedder instead of
downloading the real model, so most of the suite runs in seconds with no
network dependency. `tests/test_streaming_agent.py` uses a scripted fake
async LLM to test the guardrail logic deterministically.
`tests/test_backend_routes.py` is a real integration test — it spawns the
actual MCP subprocess through `TestClient`'s lifespan.

## Project structure

```
mcp-rag-assistant/
├── streamlit_app.py           # v1 entrypoint
├── config.py                   # shared settings (pydantic-settings)
├── app/                         # v1 MCP host (Streamlit) + shared MCPClient
│   ├── mcp_client.py             # spawns + talks to the MCP server (shared by v1 and v2)
│   ├── agent.py                   # v1's ReAct tool-calling loop
│   ├── nemotron.py                 # sync NVIDIA NIM client (v1)
│   └── ui/                          # sidebar, chat, styling (v1)
├── backend/                     # v2 MCP host (FastAPI)
│   ├── main.py                    # REST + WebSocket endpoints
│   ├── streaming_agent.py          # two-phase streaming ReAct loop
│   ├── nemotron_async.py            # async NVIDIA NIM client
│   ├── seed.py                       # seeds a demo doc on cold start
│   └── requirements.txt                # slim deps (no torch) for deployment
├── frontend/                    # v2 UI (React + Vite + TS)
│   └── src/
│       ├── App.tsx
│       ├── components/{Hero3D,ChatPanel,DocumentSidebar,...}.tsx
│       ├── hooks/useChatSocket.ts
│       ├── store/useAppStore.ts     # zustand
│       └── lib/api.ts
├── mcp_server/                  # MCP server (subprocess, shared by v1 and v2)
│   ├── server.py                  # FastMCP tool definitions
│   ├── ingestion.py                 # file loading
│   ├── chunking.py                   # recursive chunker with overlap
│   ├── embeddings.py                  # local or NVIDIA-hosted embeddings
│   └── vector_store.py                 # Chroma persistence layer
├── tests/                       # pytest suite (both v1 and v2)
├── scripts/ingest_cli.py        # bulk-ingest without launching either UI
├── render.yaml                    # backend deploy config
├── .github/workflows/ci.yml       # lint + test on push
└── Dockerfile / docker-compose.yml  # v1 (Streamlit) container
```

## Known limitations

- Render's free tier is single-instance and ephemeral — fine for a
  portfolio demo, not tuned for concurrent production traffic or durable
  storage.
- No OCR — scanned/image-only PDFs won't extract text.
- Streamlit (v1) has no clean session-teardown hook, so spawned subprocesses
  are cleaned up when the Streamlit process itself exits rather than
  per-session.

## License

MIT — see [LICENSE](LICENSE).
