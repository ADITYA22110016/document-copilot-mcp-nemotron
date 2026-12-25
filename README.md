# Document Copilot

[![CI](https://github.com/ADITYA22110016/document-copilot-mcp-nemotron/actions/workflows/ci.yml/badge.svg)](https://github.com/ADITYA22110016/document-copilot-mcp-nemotron/actions/workflows/ci.yml)
![Python 3.11](https://img.shields.io/badge/python-3.11-blue) ![License: MIT](https://img.shields.io/badge/license-MIT-green)

Ask questions about your own documents and get answers with citations. Under the hood an NVIDIA Nemotron agent talks to a separate **Model Context Protocol (MCP) server** that owns ingestion, chunking, embeddings and search. The UI never touches the vector store directly; everything goes through MCP tool calls, the same way Claude Desktop or Cursor talk to an MCP server.

![Demo: upload a policy PDF, ask two questions, expand the agent trace to see the MCP search call](assets/demo.gif)

*Recorded from a real run on 25 Dec 2026 (Nemotron 3.5 Lightning, local MiniLM embeddings). The document is a fictional bank policy in [`eval/sample_policy.md`](eval/sample_policy.md).*

## What it does

- Upload PDF, Markdown or text files. The MCP server chunks, embeds and stores them in Chroma.
- Ask a question. The agent decides when to call `search_documents`, reads the results, and streams an answer that cites the source file.
- Expand **Agent trace** under any answer to see the exact tool call and the chunks that came back.

## Quick start

```bash
git clone https://github.com/ADITYA22110016/document-copilot-mcp-nemotron.git
cd document-copilot-mcp-nemotron
cp .env.example .env          # add NVIDIA_API_KEY (free at https://build.nvidia.com)

python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn backend.main:app --port 8000          # API + MCP host

cd frontend && npm install && npm run dev      # http://localhost:5173
```

There is also the original Streamlit version (`make run`, port 8501) and a Docker setup for it (`docker compose up --build`).

## How it works

```mermaid
flowchart LR
    UI[React UI] <-- WebSocket: tool_call / tool_result / answer chunks --> Host
    subgraph Host[FastAPI backend - MCP host]
        Agent[ReAct loop] --> Client[MCP ClientSession]
    end
    Client -- JSON-RPC over stdio --> Server
    subgraph Server[MCP server - separate process]
        Tools[ingest / search / list / delete] --> Chroma[(Chroma)]
    end
    Agent -- decide + answer --> LLM[NVIDIA Nemotron]
```

A few decisions that matter:

- **Real MCP, not just the name.** `mcp_server/server.py` is a standalone FastMCP server. `app/mcp_client.py` spawns it as a subprocess and drives it with `list_tools()` / `call_tool()`. The agent can only reach the data through tools the server advertises.
- **My own ReAct loop instead of SDK function calling.** The model replies with a small JSON decision (call a tool, or ready to answer), which I parse myself. This works with any chat model and keeps every step visible.
- **Two phases so streaming works.** A partial JSON object can't be streamed, so the "decide" step is a normal call and only the final free-text answer is streamed to the browser.
- **Retrieval is enforced in code, not in the prompt.** "Always search first" in the prompt was not enough: the model sometimes answered from thin air with made-up citations. The loop now rejects `ready_to_answer` until a search has happened, and if the model still never searches (for example it replies with prose instead of JSON), the agent runs `search_documents` itself with the user's question before answering.
- **The MCP subprocess doesn't inherit your environment.** The MCP SDK passes only a short safe-list of env vars to the child process, so on a host without a `.env` file every tool call failed silently. `MCPClient` passes `os.environ` explicitly.

## Evaluation

A small end-to-end check against the running backend: 12 questions about the sample policy, including one that the document cannot answer. A question passes if the answer contains the expected fact (or, for the unanswerable one, clearly says the document doesn't cover it).

```bash
python eval/run_eval.py
```

| Metric | Result |
|---|---|
| Answer accuracy | **12 / 12** |
| Retrieval hit rate (answerable questions) | **11 / 11** |
| Refused the unanswerable question | yes |
| Median latency, question to full answer | **2.4 s** |
| p90 latency | **3.0 s** |

Run on 25 Dec 2026 with `nvidia/nemotron-3.5-lightning-30b-a3b` and `all-MiniLM-L6-v2`. Per-question results are in [`eval/results.json`](eval/results.json). It is a smoke test on one short document, not a benchmark; a bigger multi-document set is on the list below.

## Bugs found by running it

These came from using the app, not from reading the code:

1. **Skipped retrieval, invented policy.** Asked "who approves exceptions and when do they expire?", the agent answered "Vendor Risk Manager, 12 months". The document says Chief Risk Officer, 6 months. The model had returned prose instead of the JSON decision, so the loop exited without searching. Fixed with the forced-search fallback above; `test_non_json_decide_response_still_retrieves_before_answering` pins it.
2. **Questions vanished from the chat.** The store had an `addUserMessage` action that nothing called, so only answers showed up. Fixed in `ChatPanel.tsx`.
3. **Model retired.** NVIDIA retired `nemotron-3-nano-30b-a3b` on 1 Sep 2026 and every call started returning HTTP 410. Moved to Nemotron 3.5 Lightning. The new model "thinks" before answering and those tokens count against `max_tokens`, which produced empty replies, so reasoning is now off by default (`NEMOTRON_REASONING=false`) and empty content is handled.
4. **Silent tool failures on deploy** (the env-var issue above), caught by running the backend in a Render-like environment locally.

## Tests

```bash
pytest -q        # 34 tests
ruff check .
```

Vector-store tests use a deterministic fake embedder so they run offline in seconds. The streaming-agent tests drive the loop with a scripted fake LLM to cover the guardrails. `tests/test_backend_routes.py` is a real integration test that starts the MCP subprocess through FastAPI's lifespan. CI runs lint and tests for the backend and lint plus a production build for the frontend on every push.

## Project layout

```
backend/        FastAPI app: REST + WebSocket, streaming agent, async Nemotron client
mcp_server/     the MCP server: tools, chunking, embeddings, Chroma store
app/            shared MCP client, sync agent and the Streamlit UI (v1)
frontend/       React + TypeScript + Vite UI
eval/           sample document, questions and the eval script
tests/          pytest suite
```

## Deploying

`render.yaml` deploys the backend to Render (set `NVIDIA_API_KEY` in the dashboard). The frontend deploys to Vercel from `frontend/` with `VITE_API_BASE_URL` pointing at the backend. Render's free tier wipes the disk on restart, so `backend/seed.py` re-adds a demo document on startup.

## Limitations and next steps

- No OCR yet, so scanned PDFs won't extract text.
- Single-process Chroma store; fine for a demo, not for many concurrent users.
- Next: a larger multi-document eval set with retrieval recall@k, and hybrid (BM25 + vector) search.

## License

MIT
