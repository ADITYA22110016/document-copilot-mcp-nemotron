"""Hand-rolled ReAct-style agent loop: Nemotron decides when to call MCP tools.

Written manually (structured-JSON prompting + parsing) instead of relying on the
OpenAI SDK's native `tools=` function-calling parameter, so the loop works with
any chat-completions model regardless of native tool-calling support, and so the
control flow is fully inspectable rather than hidden behind an SDK feature.
"""
import json
import re
from dataclasses import dataclass, field

from app.mcp_client import MCPClient
from app.nemotron import NemotronClient
from config import settings

SYSTEM_PROMPT_TEMPLATE = """You are a helpful assistant that answers questions using the user's uploaded documents.

You have access to these tools (via MCP):
{tool_list}

Respond with ONLY a single JSON object — no prose, no markdown fences — in exactly one of these two shapes:

To call a tool:
{{"action": "tool_call", "tool": "<tool name>", "arguments": {{...}}}}

To answer the user directly once you have enough information:
{{"action": "final_answer", "answer": "<your answer, citing sources like [filename.pdf]>"}}

Rules:
- Always call search_documents at least once before answering a question about document content.
- If search_documents returns no results or says no documents are indexed, say so plainly instead of making things up.
- Never invent information that isn't in the tool results.
- Cite the source filename for every claim drawn from a document.
"""


def _format_tools(tools: list[dict]) -> str:
    lines = []
    for t in tools:
        props = t["input_schema"].get("properties", {})
        arg_hint = ", ".join(props.keys())
        lines.append(f"- {t['name']}({arg_hint}): {t['description']}")
    return "\n".join(lines)


def extract_json(text: str) -> dict | None:
    """Pull the first balanced {...} JSON object out of a possibly-messy LLM response."""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.MULTILINE).strip()
    start = text.find("{")
    if start == -1:
        return None
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(text[start:i + 1])
                except json.JSONDecodeError:
                    return None
    return None


@dataclass
class AgentStep:
    kind: str  # "tool_call" | "final_answer"
    tool: str | None = None
    arguments: dict = field(default_factory=dict)
    observation: str | None = None
    answer: str | None = None


class DocumentAgent:
    def __init__(self, mcp_client: MCPClient, llm: NemotronClient | None = None, max_steps: int | None = None):
        self.mcp = mcp_client
        self.llm = llm or NemotronClient()
        self.max_steps = max_steps or settings.max_agent_steps
        self._tools = self.mcp.list_tools()
        self._tool_names = {t["name"] for t in self._tools}

    def run(self, user_message: str, history: list[dict] | None = None) -> tuple[str, list[AgentStep]]:
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT_TEMPLATE.format(tool_list=_format_tools(self._tools))}
        ]
        messages += history or []
        messages.append({"role": "user", "content": user_message})

        steps: list[AgentStep] = []
        for _ in range(self.max_steps):
            raw = self.llm.complete(messages, temperature=0.2, max_tokens=800)
            parsed = extract_json(raw)

            if parsed is None:
                steps.append(AgentStep(kind="final_answer", answer=raw))
                return raw, steps

            action = parsed.get("action")

            if action == "tool_call":
                tool_name = parsed.get("tool", "")
                arguments = parsed.get("arguments") or {}
                if tool_name not in self._tool_names:
                    observation = f"Error: unknown tool '{tool_name}'. Available: {sorted(self._tool_names)}"
                else:
                    try:
                        observation = self.mcp.call_tool(tool_name, arguments)
                    except Exception as e:
                        observation = f"Error calling {tool_name}: {e}"

                steps.append(AgentStep(kind="tool_call", tool=tool_name, arguments=arguments, observation=observation))
                messages.append({"role": "assistant", "content": raw})
                messages.append({"role": "user", "content": f"Tool result:\n{observation}"})
                continue

            if action == "final_answer":
                answer = (parsed.get("answer") or "").strip()
                steps.append(AgentStep(kind="final_answer", answer=answer))
                return answer, steps

            steps.append(AgentStep(kind="final_answer", answer=raw))
            return raw, steps

        fallback = "I couldn't reach a confident answer within the step budget — try rephrasing your question."
        steps.append(AgentStep(kind="final_answer", answer=fallback))
        return fallback, steps
