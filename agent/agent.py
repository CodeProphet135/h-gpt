"""The agent: a tool-calling loop over the OpenAI Responses API.

The loop is the whole idea of "function calling", and it's deliberately small:

  1. Send the conversation + tool schemas to the model.
  2. The model replies with either a final answer or one/more `function_call`s.
  3. If there are function calls: run them, append their outputs, and loop.
  4. If there are none: we're done — return the text.

We keep `self.history` so the same Agent instance can hold a multi-turn chat.
"""

from __future__ import annotations

import json
import uuid
from typing import Any

from openai import AsyncOpenAI
from pydantic import BaseModel

from .config import settings
from .observability import logfire, setup_observability
from .prompts import SystemPrompt, load_system_prompt
from .tools import TOOL_SCHEMAS, dispatch

setup_observability()


class ToolCall(BaseModel):
    name: str
    arguments: dict[str, Any]
    result: Any


class RunResult(BaseModel):
    """What one `agent.run(...)` call produced — handy for the UI and for evals."""

    answer: str
    tool_calls: list[ToolCall]
    session_id: str
    prompt_version: str
    model: str


class Agent:
    def __init__(self, model: str | None = None, session_id: str | None = None) -> None:
        self.model = model or settings.agent_model
        # A stable id for this whole conversation. Use the caller's (e.g. Chainlit's
        # session id) when given, otherwise generate one. Stamped on every run span so
        # you can query all turns of a session via attributes->>'session_id'.
        self.session_id = session_id or uuid.uuid4().hex
        self.client = AsyncOpenAI(api_key=settings.openai_api_key)
        self.prompt: SystemPrompt = load_system_prompt()
        # Conversation items accumulate across turns (Responses API "input" list).
        self.history: list[Any] = []

    async def run(self, user_message: str) -> RunResult:
        with logfire.span(
            "agent.run",
            user_message=user_message,
            session_id=self.session_id,
            prompt_version=self.prompt.version,
            model=self.model,
        ):
            self.history.append({"role": "user", "content": user_message})
            tool_calls: list[ToolCall] = []

            for _ in range(settings.agent_max_tool_iterations):
                response = await self.client.responses.create(
                    model=self.model,
                    instructions=self.prompt.body,  # system prompt, not stored in history
                    input=self.history,
                    tools=TOOL_SCHEMAS,
                )

                # Persist everything the model produced so the next turn has context.
                self.history += response.output

                calls = [item for item in response.output if item.type == "function_call"]
                if not calls:
                    # No tools requested -> this is the final answer.
                    return RunResult(
                        answer=response.output_text,
                        tool_calls=tool_calls,
                        session_id=self.session_id,
                        prompt_version=self.prompt.version,
                        model=self.model,
                    )

                # Execute each requested tool and feed results back in.
                for call in calls:
                    raw_args = json.loads(call.arguments or "{}")
                    result = await dispatch(call.name, raw_args)
                    tool_calls.append(
                        ToolCall(name=call.name, arguments=raw_args, result=result)
                    )
                    self.history.append(
                        {
                            "type": "function_call_output",
                            "call_id": call.call_id,
                            "output": json.dumps(result),
                        }
                    )

            # Safety valve: too many tool round-trips.
            return RunResult(
                answer=(
                    "I wasn't able to finish within the tool-call limit. "
                    "Try rephrasing or asking something more specific."
                ),
                tool_calls=tool_calls,
                session_id=self.session_id,
                prompt_version=self.prompt.version,
                model=self.model,
            )
