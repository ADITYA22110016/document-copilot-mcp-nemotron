import json

from app.agent import DocumentAgent, extract_json

TOOLS = [
    {
        "name": "search_documents",
        "description": "search",
        "input_schema": {"properties": {"query": {"type": "string"}}},
    }
]


class FakeMCPClient:
    def __init__(self, tools=TOOLS):
        self._tools = tools
        self.calls = []

    def list_tools(self):
        return self._tools

    def call_tool(self, name, arguments):
        self.calls.append((name, arguments))
        return f"results for {arguments.get('query', '')}"


class ScriptedLLM:
    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = 0

    def complete(self, messages, temperature=0.2, max_tokens=800):
        response = self._responses[self.calls]
        self.calls += 1
        return response


# ── extract_json ──────────────────────────────────────────────────────────

def test_extract_json_plain():
    assert extract_json('{"action": "final_answer", "answer": "hi"}') == {
        "action": "final_answer", "answer": "hi"
    }


def test_extract_json_with_markdown_fence():
    text = '```json\n{"action": "final_answer", "answer": "hi"}\n```'
    assert extract_json(text) == {"action": "final_answer", "answer": "hi"}


def test_extract_json_embedded_in_prose():
    text = 'Sure, here you go: {"action": "tool_call", "tool": "x", "arguments": {}} thanks!'
    assert extract_json(text) == {"action": "tool_call", "tool": "x", "arguments": {}}


def test_extract_json_returns_none_for_invalid():
    assert extract_json("not json at all") is None
    assert extract_json("{broken json") is None


# ── DocumentAgent.run ────────────────────────────────────────────────────

def test_agent_calls_tool_then_answers():
    tool_call = json.dumps({"action": "tool_call", "tool": "search_documents", "arguments": {"query": "cats"}})
    final = json.dumps({"action": "final_answer", "answer": "Cats are great [doc.txt]."})
    mcp = FakeMCPClient()
    llm = ScriptedLLM([tool_call, final])

    agent = DocumentAgent(mcp_client=mcp, llm=llm, max_steps=4)
    answer, steps = agent.run("Tell me about cats")

    assert answer == "Cats are great [doc.txt]."
    assert mcp.calls == [("search_documents", {"query": "cats"})]
    assert [s.kind for s in steps] == ["tool_call", "final_answer"]


def test_agent_treats_non_json_response_as_final_answer():
    mcp = FakeMCPClient()
    llm = ScriptedLLM(["Just a plain text answer, no JSON."])

    agent = DocumentAgent(mcp_client=mcp, llm=llm, max_steps=4)
    answer, steps = agent.run("hello")

    assert answer == "Just a plain text answer, no JSON."
    assert mcp.calls == []
    assert steps[0].kind == "final_answer"


def test_agent_unknown_tool_reports_error_and_continues():
    bad_call = json.dumps({"action": "tool_call", "tool": "not_a_real_tool", "arguments": {}})
    final = json.dumps({"action": "final_answer", "answer": "done"})
    mcp = FakeMCPClient()
    llm = ScriptedLLM([bad_call, final])

    agent = DocumentAgent(mcp_client=mcp, llm=llm, max_steps=4)
    answer, steps = agent.run("hello")

    assert answer == "done"
    assert mcp.calls == []  # never actually invoked, tool name was invalid
    assert "unknown tool" in steps[0].observation


def test_agent_stops_after_max_steps():
    tool_call = json.dumps({"action": "tool_call", "tool": "search_documents", "arguments": {"query": "x"}})
    mcp = FakeMCPClient()
    llm = ScriptedLLM([tool_call, tool_call, tool_call])

    agent = DocumentAgent(mcp_client=mcp, llm=llm, max_steps=3)
    answer, steps = agent.run("hello")

    assert "step budget" in answer
    assert len(steps) == 4  # 3 tool calls + fallback final_answer
    assert len(mcp.calls) == 3
