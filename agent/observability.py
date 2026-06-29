"""The easiest useful observability: Pydantic Logfire.

`logfire.instrument_openai()` automatically traces every OpenAI request/response
(model, tokens, tool calls, latency). With no LOGFIRE_TOKEN set it simply prints
spans to your console; with a token it also ships them to logfire.pydantic.dev.

Everything here is guarded so observability can never crash the app.
"""

from __future__ import annotations

import os

import logfire

from .prompts import load_system_prompt

_configured = False


def setup_observability() -> None:
    global _configured
    if _configured:
        return
    try:
        logfire.configure(
            service_name="h-gpt",
            # Prompt semver as the service version -> dashboard traces correlate
            # behaviour with the exact prompt version that produced them.
            service_version=load_system_prompt().version,
            # Railway injects RAILWAY_ENVIRONMENT_NAME (e.g. "production"); locally
            # there's none, so we fall back to "local". Lets you split prod vs. dev.
            environment=os.getenv("RAILWAY_ENVIRONMENT_NAME", "local"),
            # Only send to the cloud if a token is present; otherwise console-only.
            send_to_logfire="if-token-present",
            console=logfire.ConsoleOptions(min_log_level="info"),
        )
        # Auto-trace all OpenAI SDK calls (sync + async).
        logfire.instrument_openai()
    except Exception as exc:  # pragma: no cover - observability must never break the app
        print(f"[observability] Logfire setup skipped: {exc}")
    _configured = True


# Re-export so callers can do `from agent.observability import logfire`.
__all__ = ["logfire", "setup_observability"]
