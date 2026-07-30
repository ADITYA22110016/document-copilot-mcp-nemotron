"""Tests for backend/streaming_agent.py — no network, no subprocess.

test_forces_search_before_answering is a regression test for a real bug found
during manual testing: the model would jump straight to "ready_to_answer"
without searching and then hallucinate citations. The fix was a programmatic
guardrail (reject ready_to_answer until a search has actually happened), not
just stronger prompt wording — this test pins that behavior.
"""
import json

from backend.streaming_agent import run_streaming

TOOLS = [
    {
        "name": "search_documents",
        "description": "search",
        "input_schema": {"properties": {"query": {"type": "string"}}},
    }
]


class FakeMCPClient:
    def __init__(self):
        self.calls = []

    def call_tool(self, name, arguments):
        self.calls.append((name, arguments))
        return f"results for {arguments.get('query', '')}"


class FakeAsyncNemotron:
    def __init__(self, decide_responses, answer_chunks=("Here ", "is ", "the answer.")):
        self._decide_responses = list(decide_responses)
        self._answer_chunks = list(answer_chunks)
        self.decide_calls = 0

    async def decide(self, messages, max_tokens=400):
        response = self._decide_responses[self.decide_calls]
        self.decide_calls += 1
        return response

    async def stream_answer(self, messages, max_tokens=1024):
        for chunk in self._answer_chunks:
            yield chunk


async def _collect(agen):
    return [event async for event in agen]


async def test_normal_tool_call_then_answer():
    mcp = FakeMCPClient()
    llm = FakeAsyncNemotron(decide_responses=[
        json.dumps({"action": "tool_call", "tool": "search_documents", "arguments": {"query": "cats"}}),
        json.dumps({"action": "ready_to_answer"}),
    ])

    events = await _collect(run_streaming(mcp, llm, TOOLS, "Tell me about cats", max_steps=4))

    assert [e["type"] for e in events] == [
        "tool_call", "tool_result", "answer_start", "answer_chunk", "answer_chunk", "answer_chunk", "answer_done",
    ]
    assert mcp.calls == [("search_documents", {"query": "cats"})]
    assert events[-1]["answer"] == "Here is the answer."


async def test_forces_search_before_answering():
    """Regression test: model tries to skip straight to ready_to_answer."""
    mcp = FakeMCPClient()
    llm = FakeAsyncNemotron(decide_responses=[
        json.dumps({"action": "ready_to_answer"}),  # tries to skip the search
        json.dumps({"action": "tool_call", "tool": "search_documents", "arguments": {"query": "x"}}),
        json.dumps({"action": "ready_to_answer"}),  # now allowed, since it has searched
    ])

    events = await _collect(run_streaming(mcp, llm, TOOLS, "hello", max_steps=4))

    types = [e["type"] for e in events]
    assert "tool_call" in types
    assert types.index("tool_call") < types.index("answer_start")
    assert mcp.calls == [("search_documents", {"query": "x"})]


async def test_gives_up_after_max_steps_without_ever_searching():
    """If the model stubbornly refuses to search even after nudging, the loop
    must still terminate (bounded by max_steps) rather than hang forever."""
    mcp = FakeMCPClient()
    llm = FakeAsyncNemotron(decide_responses=[json.dumps({"action": "ready_to_answer"})] * 4)

    events = await _collect(run_streaming(mcp, llm, TOOLS, "hi", max_steps=4))

    assert not any(e["type"] == "tool_call" for e in events)
    assert mcp.calls == []
    assert events[-1]["type"] == "answer_done"


async def test_unknown_tool_reports_error_and_continues():
    """An unknown/failed tool call must not satisfy the has_searched guardrail —
    the model still has to call the real search_documents tool afterward."""
    mcp = FakeMCPClient()
    llm = FakeAsyncNemotron(decide_responses=[
        json.dumps({"action": "tool_call", "tool": "not_a_real_tool", "arguments": {}}),
        json.dumps({"action": "tool_call", "tool": "search_documents", "arguments": {"query": "x"}}),
        json.dumps({"action": "ready_to_answer"}),
    ])

    events = await _collect(run_streaming(mcp, llm, TOOLS, "hi", max_steps=4))

    tool_results = [e for e in events if e["type"] == "tool_result"]
    assert "unknown tool" in tool_results[0]["observation"]
    assert mcp.calls == [("search_documents", {"query": "x"})]  # only the real tool actually invoked
    assert events[-1]["type"] == "answer_done"


async def test_non_json_decide_response_falls_through_to_answer():
    mcp = FakeMCPClient()
    llm = FakeAsyncNemotron(decide_responses=["not json at all"])

    events = await _collect(run_streaming(mcp, llm, TOOLS, "hi", max_steps=4))

    assert events[0]["type"] == "answer_start"
    assert mcp.calls == []
