# Document Copilot — RAG over MCP with NVIDIA Nemotron

A Streamlit app that answers questions about your documents by having an LLM
(NVIDIA Nemotron) drive a real **Model Context Protocol (MCP)** tool-calling
loop against a locally-hosted RAG server — not a shortcut that just imports
Python functions into the UI.

Upload a PDF/Markdown/text file, ask a question, and watch the agent decide
for itself when to call `search_documents`, inspect what came back, and
answer with citations.

![Document Copilot answering a question with a visible MCP tool call and citation](assets/screenshot.png)

## Why this is a real MCP integration, not a demo of the name

A lot of "MCP" sample apps spawn an MCP server file but then have their UI
import the underlying functions directly — the server never actually gets
talked to. This app doesn't do that:

- `mcp_server/server.py` is a standalone [FastMCP](https://github.com/modelcontextprotocol/python-sdk)
  server exposing four tools (`ingest_document`, `search_documents`,
  `list_documents`, `delete_document`) over stdio.
- `app/mcp_client.py` is the **host-side** client: it spawns that server as a
  subprocess and drives it through a genuine `ClientSession` — tool discovery
  via `list_tools()`, invocation via `call_tool()` — exactly like Claude
  Desktop or any other MCP host would.
- The agent loop (`app/agent.py`) only ever sees tools the server advertised;
  it has no other way to reach the vector store.

## Architecture

```mermaid
flowchart LR
    subgraph Streamlit["Streamlit (MCP Host)"]
        UI[Chat + document sidebar]
        Agent[ReAct agent loop]
        Client[MCP Client<br/>ClientSession over stdio]
    end

    subgraph Server["mcp_server (subprocess)"]
        Tools[FastMCP tools:<br/>ingest_document · search_documents<br/>list_documents · delete_document]
        Chunker[Chunking]
        Embed[Local embeddings<br/>sentence-transformers]
        Chroma[(Chroma<br/>vector store)]
    end

    Nemotron[NVIDIA Nemotron<br/>NIM API]

    UI --> Agent
    Agent -- "1. decide + call tool" --> Client
    Client -- "MCP / JSON-RPC over stdio" --> Tools
    Tools --> Chunker --> Embed --> Chroma
    Tools -- "search results" --> Chroma
    Client -- "2. tool result" --> Agent
    Agent -- "3. reason / answer" --> Nemotron
    Nemotron -- "response" --> Agent
    Agent --> UI
```

**Design decisions worth knowing about:**

- **Hand-rolled ReAct loop, not SDK function-calling.** `app/agent.py`
  prompts Nemotron to reply with strict JSON (`tool_call` or `final_answer`)
  and parses it itself, rather than relying on the OpenAI SDK's `tools=`
  parameter. That keeps the control flow inspectable and portable across any
  chat-completions model, regardless of native tool-calling support.
- **Local embeddings, remote generation.** Retrieval runs on every chunk of
  every document, so embeddings use a local `sentence-transformers` model
  (free, offline, fast). Only generation goes through the NVIDIA API — one
  API key, used where it actually adds value.
- **Persistent subprocess, not one-shot spawns.** Streamlit reruns its whole
  script on every interaction, but spawning a fresh MCP server (and reloading
  the embedding model) on every click would be unusably slow. `MCPClient`
  runs its own asyncio event loop on a background thread and keeps the
  subprocess + session alive for the life of the browser session.

## Features

- 📄 Ingest PDF / Markdown / plain-text documents
- 🔍 Semantic search via local embeddings + Chroma
- 🤖 Agentic Q&A — the model decides when it needs to search vs. answer directly
- 🔗 Inline source citations
- 🧵 Visible agent trace — expand any answer to see exactly which tools were called and what they returned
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

### 2. Install and run

```bash
make install
source .venv/bin/activate
make run
```

Open http://localhost:8501, upload a document, and ask a question.

### Docker

```bash
docker compose up --build
```

### Running the MCP server standalone (e.g. to debug with the MCP Inspector)

```bash
make server
```

## Testing

```bash
make test   # pytest — chunking, vector store, ingestion, agent parsing
make lint   # ruff
```

Vector-store tests use a deterministic hash-based fake embedder instead of
downloading the real model, so the suite runs in seconds with no network
dependency and no GPU/CPU cost. The chunking and agent-parsing logic is
tested as pure functions with no I/O at all.

## Project structure

```
mcp-rag-assistant/
├── streamlit_app.py        # entrypoint
├── config.py                # shared settings (pydantic-settings)
├── app/                      # MCP host (Streamlit side)
│   ├── mcp_client.py          # spawns + talks to the MCP server
│   ├── agent.py                # ReAct tool-calling loop
│   ├── nemotron.py              # NVIDIA NIM API client
│   └── ui/                       # sidebar, chat, styling
├── mcp_server/                # MCP server (subprocess)
│   ├── server.py                # FastMCP tool definitions
│   ├── ingestion.py               # file loading
│   ├── chunking.py                 # recursive chunker with overlap
│   ├── embeddings.py                # local sentence-transformers wrapper
│   └── vector_store.py               # Chroma persistence layer
├── tests/                    # pytest suite
├── scripts/ingest_cli.py     # bulk-ingest without launching the UI
├── .github/workflows/ci.yml  # lint + test on push
└── Dockerfile / docker-compose.yml
```

## Known limitations

- Single-process demo: the MCP client is created once per Streamlit browser
  session, so concurrent users each get their own server subprocess — fine
  for a portfolio/demo deployment, not tuned for high-concurrency production
  use.
- No OCR — scanned/image-only PDFs won't extract text.
- Streamlit has no clean session-teardown hook, so spawned subprocesses are
  cleaned up when the Streamlit process itself exits rather than per-session.

## License

MIT — see [LICENSE](LICENSE).
