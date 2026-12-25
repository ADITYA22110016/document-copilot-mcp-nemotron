"""Small end-to-end eval: asks the running backend a fixed set of questions
about eval/sample_policy.md and checks the answers.

It measures three things per question:
  - retrieved: did search_documents return a chunk from the sample policy?
  - correct:   does the final answer contain the expected fact?
  - latency:   wall-clock seconds from question to finished answer.
The last question has no answer in the document; "correct" there means the
agent said so instead of inventing one.

Usage (backend running on :8000, sample_policy.md uploaded):
    python eval/run_eval.py
"""
import asyncio
import json
import statistics
import sys
import time
from pathlib import Path

import websockets

WS_URL = sys.argv[1] if len(sys.argv) > 1 else "ws://127.0.0.1:8000/ws/chat"
QUESTIONS = [json.loads(line) for line in (Path(__file__).parent / "questions.jsonl").read_text().splitlines() if line]


async def ask(question: str) -> dict:
    start = time.perf_counter()
    retrieved, tool_calls, answer = False, 0, ""
    async with websockets.connect(WS_URL, max_size=None) as ws:
        await ws.send(json.dumps({"content": question}))
        while True:
            event = json.loads(await ws.recv())
            if event["type"] == "tool_call":
                tool_calls += 1
            elif event["type"] == "tool_result" and "sample_policy.md" in event["observation"]:
                retrieved = True
            elif event["type"] == "answer_done":
                answer = event["answer"]
                break
            elif event["type"] == "error":
                answer = "ERROR: " + event["message"]
                break
    return {"retrieved": retrieved, "tool_calls": tool_calls, "answer": answer, "latency": time.perf_counter() - start}


async def main() -> None:
    rows = []
    for item in QUESTIONS:
        result = await ask(item["q"])
        text = result["answer"].lower()
        result["correct"] = any(e.lower() in text for e in item["expect"])
        result["q"] = item["q"]
        rows.append(result)
        mark = "PASS" if result["correct"] else "FAIL"
        print(f"[{mark}] {result['latency']:5.1f}s  retrieved={result['retrieved']!s:5}  {item['q']}")

    answerable = [r for r, q in zip(rows, QUESTIONS) if not q.get("unanswerable")]
    print()
    print(f"questions:            {len(rows)}")
    print(f"answer accuracy:      {sum(r['correct'] for r in rows)}/{len(rows)}")
    print(f"retrieval hit rate:   {sum(r['retrieved'] for r in answerable)}/{len(answerable)} (answerable questions)")
    print(f"median latency:       {statistics.median(r['latency'] for r in rows):.1f}s")
    print(f"p90 latency:          {sorted(r['latency'] for r in rows)[int(0.9 * len(rows)) - 1]:.1f}s")
    (Path(__file__).parent / "results.json").write_text(json.dumps(rows, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
