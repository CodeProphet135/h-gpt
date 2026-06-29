# h-gpt

> A hand-rolled OpenAI function-calling agent — built to expose the engineering
> patterns behind tool use, not hide them behind a framework.

[![Live Demo](https://img.shields.io/badge/demo-live-brightgreen)](https://h-gpt-production.up.railway.app/)
[![Observability](https://img.shields.io/badge/observability-logfire-blue)](https://logfire.pydantic.dev/)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue)](https://www.python.org/)
[![Docker](https://img.shields.io/badge/docker-compose-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)

## 🚀 Live Demo

| Link | Description |
|------|-------------|
| [h-gpt-production.up.railway.app](https://h-gpt-production.up.railway.app/) | Live chat app |
| [Logfire](https://logfire.pydantic.dev/) | Every LLM call and tool invocation is traced in production (dashboard is private to the project — see [Observability](#observability)) |

---

## Overview

`h-gpt` is a **from-scratch implementation of an OpenAI function-calling agent**. The
goal is to make every layer of the agentic system explicit and readable — the tool
dispatch, the loop control flow, prompt versioning, observability, and evals — then
ship it to production so the whole stack is verifiable end-to-end.

This is **not** a wrapper around LangChain, LlamaIndex, or any agent framework. Every
design decision is intentional and documented.

---

## Tech Stack

| Layer | Technology |
|-------|------------|
| Language / Runtime | Python 3.12, `uv` |
| LLM | OpenAI via Python SDK (`gpt-4o-mini` default) |
| Tool Schemas | Pydantic (`model_json_schema()`) |
| Observability | Pydantic Logfire |
| Chat UI | Chainlit |
| Containerization | Docker / Docker Compose |
| Hosting | Railway |
| Evals | Custom runner |

---

## What This Project Demonstrates

### Tool Calling, Done Properly
Tool argument schemas are derived directly from **Pydantic models** (`model_json_schema()`),
validated on ingress, and dispatched through a **typed registry** — not a string-keyed
`if/else` chain. Adding a new tool means adding a Pydantic model and registering it;
nothing else changes.

### A Minimal, Explicit Agentic Loop
The control flow lives in `agent/agent.py` and uses the **OpenAI Responses API**.

No opaque frameworks used.

### Production Observability with Logfire
Every LLM call and tool invocation is **automatically traced** via Pydantic Logfire —
tagged with session ID, prompt version, and environment (`local` vs `production`). Spans
print to the console locally and ship to a private Logfire project dashboard in
production (Logfire dashboards require login + org membership — they're not public links).

### Prompt-as-Config
The system prompt lives in `prompts/system_prompt.md` with **semver in its YAML
frontmatter**. Prompt changes are tracked like any other dependency, and the active
version is logged on every run.

### Evals as a First-Class Artifact
A small, **dependency-free eval runner** (`evals/run_evals.py`) asserts on
tool-selection correctness — not just output text. You can read it top to bottom
without knowing any eval framework.

### Reproducible Deployment
Containerized with **Docker**, deployed to **Railway**, with the full deploy/verify
runbook encoded as a [Claude Code skill](.claude/skills/deploy-to-railway/SKILL.md)
so the process is repeatable rather than tribal knowledge.

---

## Architecture

```
app.py  (Chainlit UI)
└── agent/agent.py          ← the tool-calling loop (~80 lines)
     ├── agent/prompts.py   ← loads versioned system prompt from YAML frontmatter
     ├── agent/tools.py     ← get_weather + web_search (schemas from Pydantic)
     ├── agent/config.py    ← settings loaded from .env via Pydantic BaseSettings
     └── agent/observability.py  ← Logfire auto-instrumentation
```

---

## Setup

### Prerequisites
- Docker + Docker Compose

### Install

**Quickest path** — `install.sh` prompts for your API keys, writes `.env`, then
builds and starts the same Docker container described below:

```bash
git clone https://github.com/<your-username>/h-gpt.git
cd h-gpt
./install.sh
```

**Manual path** — the explicit version of what the script above automates:

```bash
git clone https://github.com/<your-username>/h-gpt.git
cd h-gpt
cp .env.example .env   # Fill in the values described in the "Environment Variables" section below
docker compose up --build
# → open http://localhost:8000  (-w is enabled, so edits to agent/, prompts/, app.py auto-reload)
```

### Environment Variables

| Variable | Required? | Default | Description |
|----------|-----------|---------|-------------|
| `OPENAI_API_KEY` | **Yes** | — | The app won't start without it. Every request routes through the Responses API. |
| `LOGFIRE_TOKEN` | Optional locally, **required in prod** | — | Ships traces to your [Logfire dashboard](https://logfire.pydantic.dev). Without it, spans still print to console — nothing breaks locally. Get one at **Logfire → Project Settings → Write tokens**. |
| `AGENT_MODEL` | No | `gpt-4o-mini` | Any OpenAI model that supports function calling. |
| `AGENT_MAX_TOOL_ITERATIONS` | No | `5` | Caps tool-calling round-trips per message to prevent runaway loops. |

> **Production note:** For Railway deploys, these variables are set as Railway
> environment variables — never committed to git. See the full runbook in
> [`.claude/skills/deploy-to-railway/SKILL.md`](.claude/skills/deploy-to-railway/SKILL.md).

---

## Observability

Spans are printed to your terminal by default (model, token counts, latency, tool
calls). To also route them to a hosted dashboard:

1. Create a project at [logfire.pydantic.dev](https://logfire.pydantic.dev) and grab
   a write token from **Project Settings → Write tokens**.
2. Set `LOGFIRE_TOKEN` in your `.env`.
3. Restart the app (`docker compose up --build`) — traces will flow to your
   project dashboard automatically.

The production deployment ships real traces to a Logfire project dashboard —
private to the project (Logfire requires login + org membership to view a
dashboard, so it isn't a public link), but the same `agent.run` / LLM / tool
spans shown in the architecture above are what land there.

---

## Prompt Versioning

The system prompt is stored in `prompts/system_prompt.md` with a YAML frontmatter block:

```yaml
---
version: 1.2.0
---
```

To update the prompt:
1. Edit `prompts/system_prompt.md`.
2. Bump the `version:` field (semver).
3. The new version is reflected in the UI and logged on every request — no code change
   needed.

---

## Running the Evals

```bash
docker compose run --rm evals
```

Runs the same image as the app, but executes `evals/run_evals.py` once and exits
instead of serving the chat UI — so this needs nothing beyond the Docker setup
above (no host Python/`uv` required).

The eval runner is intentionally dependency-free. It asserts that the agent selects the
**correct tool** given a test prompt — a more meaningful signal than fuzzy output
matching. Read `evals/run_evals.py` top to bottom to understand the whole suite.

---

## Project Structure

```
h-gpt/
├── app.py                          # Chainlit entrypoint
├── agent/
│   ├── agent.py                    # Core agentic loop
│   ├── tools.py                    # get_weather, web_search + Pydantic schemas
│   ├── prompts.py                  # Prompt loader (parses semver frontmatter)
│   ├── config.py                   # Pydantic BaseSettings
│   └── observability.py            # Logfire setup
├── evals/
│   └── run_evals.py                # No-framework eval runner
├── prompts/
│   └── system_prompt.md            # Versioned system prompt
├── .claude/
│   └── skills/deploy-to-railway/
│       └── SKILL.md                # Reproducible deploy runbook
├── docker-compose.yml
├── Dockerfile
├── pyproject.toml
└── .env.example
```

---

## Design Decisions

**Why no agent framework?**
Frameworks are great for shipping fast. They're bad for understanding what's actually
happening. This project is explicitly about making the agentic patterns visible — if
you can read the loop, you can reason about it, extend it, and debug it.

**Why Pydantic for tool schemas?**
`model_json_schema()` gives you a JSON Schema from a Pydantic model for free. The same
model validates incoming tool results, so the schema definition and runtime validation
stay in sync automatically.

**Why a versioned prompt?**
Prompt changes have the same operational impact as code changes. Tracking them with
semver in frontmatter — rather than inline strings in Python — makes regressions
debuggable: you can correlate a Logfire trace to an exact prompt version.

**Why Railway?**
Zero-config container deploys with built-in environment variable management. The
[deploy skill](.claude/skills/deploy-to-railway/SKILL.md) makes the process fully
reproducible.

---

## License

MIT
