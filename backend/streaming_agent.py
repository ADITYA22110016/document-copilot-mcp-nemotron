"""Streaming ReAct agent loop for the FastAPI backend.

Two phases, unlike app/agent.py's single-phase JSON-with-embedded-answer:

1. Decide phase (not streamed): the model replies with strict JSON — either a
   tool call or "ready_to_answer". Fast, and JSON is easy to parse whole.
2. Answer phase (streamed): once ready, a follow-up call *without* the JSON
   constraint asks the model to answer in plain text; chunks are yielded as
   they arrive. This sidesteps the hard problem of streaming partial JSON —
   only the phase that's actually free text gets streamed to the client.

Reuses extract_json and format_tools from app/agent.py rather than
duplicating the parsing logic.
"""
import asyncio
from collections.abc import AsyncIterator

from app.agent import extract_json, format_tools
from app.mcp_client import MCPClient
from backend.nemotron_async import AsyncNemotronClient
from config import settings

DECIDE_SYSTEM_PROMPT = """You are a helpful assistant that answers questions using the user's uploaded documents.

You have access to these tools (via MCP):
{tool_list}

Respond with ONLY a single JSON object — no prose, no markdown fences — in exactly one of these two shapes:

To call a tool:
{{"action": "tool_call", "tool": "<tool name>", "arguments": {{...}}}}

To indicate you have enough information to answer:
{{"action": "ready_to_answer"}}

Rules:
- Always call search_documents at least once before answering a question about document content.
- Call ready_to_answer as soon as you have enough information — don't over-search.
"""

ANSWER_SYSTEM_PROMPT = """You are a helpful assistant answering the user's question using the \
document search results already gathered in this conversation.

Rules:
- Answer in plain text, no JSON.
- Cite the source filename for every claim drawn from a document, like [filename.pdf].
- If the gathered results don't contain the answer, say so plainly instead of making things up.
"""


async def run_streaming(
    mcp: MCPClient,
    llm: AsyncNemotronClient,
    tools: list[dict],
    user_message: str,
    history: list[dict] | None = None,
    max_steps: int | None = None,
) -> AsyncIterator[dict]:
    max_steps = max_steps or settings.max_agent_steps
    tool_names = {t["name"] for t in tools}

    messages = [{"role": "system", "content": DECIDE_SYSTEM_PROMPT.format(tool_list=format_tools(tools))}]
    messages += history or []
    messages.append({"role": "user", "content": user_message})

    has_searched = False
    for _ in range(max_steps):
        raw = await llm.decide(messages)
        parsed = extract_json(raw)
        action = parsed.get("action") if parsed else None

        if action == "ready_to_answer" and not has_searched:
            # The model doesn't reliably follow "always search first" as a plain
            # instruction (observed: it jumps straight to ready_to_answer and then
            # hallucinates citations). Enforce it programmatically instead of just
            # asking nicely — nudge and let it try again, bounded by max_steps.
            messages.append({"role": "assistant", "content": raw})
            messages.append({"role": "user", "content": (
                "You haven't called search_documents yet. Call it with a relevant "
                "query before deciding you're ready to answer."
            )})
            continue

        if action != "tool_call":
            break

        tool_name = parsed.get("tool", "")
        arguments = parsed.get("arguments") or {}

        yield {"type": "tool_call", "tool": tool_name, "arguments": arguments}

        if tool_name not in tool_names:
            observation = f"Error: unknown tool '{tool_name}'. Available: {sorted(tool_names)}"
        else:
            try:
                observation = await asyncio.to_thread(mcp.call_tool, tool_name, arguments)
            except Exception as e:
                observation = f"Error calling {tool_name}: {e}"

        yield {"type": "tool_result", "tool": tool_name, "observation": observation}

        if tool_name == "search_documents" and not observation.startswith("Error"):
            has_searched = True

        messages.append({"role": "assistant", "content": raw})
        messages.append({"role": "user", "content": f"Tool result:\n{observation}"})

    if not has_searched and "search_documents" in tool_names:
        # Last line of defence. The nudge above only fires when the model says
        # ready_to_answer; if it returns malformed JSON or prose instead, the loop
        # exits without ever retrieving and the answer phase happily invents a
        # policy (seen in a live run: "exceptions expire after 12 months" when the
        # document says 6). Run the search ourselves with the raw question.
        arguments = {"query": user_message, "top_k": 5}
        yield {"type": "tool_call", "tool": "search_documents", "arguments": arguments, "forced": True}
        try:
            observation = await asyncio.to_thread(mcp.call_tool, "search_documents", arguments)
        except Exception as e:
            observation = f"Error calling search_documents: {e}"
        yield {"type": "tool_result", "tool": "search_documents", "observation": observation}
        messages.append({"role": "user", "content": f"Tool result:\n{observation}"})

    answer_messages = [{"role": "system", "content": ANSWER_SYSTEM_PROMPT}] + messages[1:]

    yield {"type": "answer_start"}
    full_answer = ""
    try:
        async for delta in llm.stream_answer(answer_messages):
            full_answer += delta
            yield {"type": "answer_chunk", "text": delta}
    except Exception as e:
        yield {"type": "error", "message": str(e)}
        return

    yield {"type": "answer_done", "answer": full_answer.strip()}
