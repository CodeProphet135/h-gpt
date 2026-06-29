"""A minimal eval runner — no framework, so you can see exactly how it works.

For each case in dataset.yaml we run the agent and assert:
  - the right tools were (or weren't) called
  - expected keywords show up in the answer

Run with:  uv run python -m evals.run_evals
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import yaml
from pydantic import BaseModel

from agent.agent import Agent

DATASET = Path(__file__).resolve().parent / "dataset.yaml"


class Case(BaseModel):
    name: str
    input: str
    expect_tools: list[str] = []
    expect_keywords: list[str] = []


def check(case: Case, tools_called: list[str], answer: str) -> list[str]:
    """Return a list of failure messages (empty == pass)."""
    failures: list[str] = []
    called = set(tools_called)

    for tool in case.expect_tools:
        if tool not in called:
            failures.append(f"expected tool '{tool}' to be called (got {sorted(called)})")

    if not case.expect_tools and called:
        failures.append(f"expected NO tools, but {sorted(called)} were called")

    low = answer.lower()
    for kw in case.expect_keywords:
        if kw.lower() not in low:
            failures.append(f"expected keyword '{kw}' in answer")

    return failures


async def main() -> int:
    cases = [Case(**c) for c in yaml.safe_load(DATASET.read_text())]
    passed = 0

    for case in cases:
        # Fresh agent per case so chats don't bleed into each other.
        result = await Agent().run(case.input)
        tools_called = [tc.name for tc in result.tool_calls]
        failures = check(case, tools_called, result.answer)

        status = "PASS" if not failures else "FAIL"
        if not failures:
            passed += 1
        print(f"[{status}] {case.name}  (tools: {tools_called or 'none'})")
        for f in failures:
            print(f"        - {f}")

    total = len(cases)
    print(f"\n{passed}/{total} cases passed.")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
