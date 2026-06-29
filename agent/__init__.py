"""A small, readable AI chat agent built on the OpenAI Responses API.

Modules:
- config:         environment/settings via pydantic-settings
- prompts:        loads the semver-versioned system prompt
- observability:  Logfire setup (auto-instruments the OpenAI SDK)
- tools:          weather + web_search, with Pydantic-defined schemas
- agent:          the tool-calling loop (Agent class)
"""
