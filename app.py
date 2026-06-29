"""Chainlit chat frontend. Intentionally thin — all logic lives in the `agent` package.

Run with:  uv run chainlit run app.py -w
"""

import chainlit as cl

from agent.agent import Agent
from agent.observability import logfire


@cl.on_chat_start
async def on_chat_start() -> None:
    # Tie Logfire traces to Chainlit's session id, so every turn of this chat
    # shares one session_id you can filter on in the dashboard.
    agent = Agent(session_id=cl.context.session.id)
    cl.user_session.set("agent", agent)
    await cl.Message(
        content=(
            f"👋 Hi! I can check the **weather** and **search the web**.\n\n"
            f"_(model: `{agent.model}`, prompt v{agent.prompt.version}, "
            f"session `{agent.session_id}`)_"
        )
    ).send()


@cl.on_message
async def on_message(message: cl.Message) -> None:
    agent: Agent = cl.user_session.get("agent")

    try:
        result = await agent.run(message.content)
    except Exception as exc:
        # Don't fail silently: log the full error server-side, show a short one in the UI.
        logfire.exception("agent.run failed")
        await cl.Message(
            content=f"⚠️ Sorry, something went wrong: `{type(exc).__name__}: {exc}`"
        ).send()
        return

    # Surface which tools ran, so the function-calling is visible in the UI.
    if result.tool_calls:
        steps = "\n".join(
            f"- `{tc.name}({tc.arguments})`" for tc in result.tool_calls
        )
        async with cl.Step(name="tool calls") as step:
            step.output = steps

    await cl.Message(content=result.answer).send()
