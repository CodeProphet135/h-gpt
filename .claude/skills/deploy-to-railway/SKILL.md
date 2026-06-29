---
name: deploy-to-railway
description: Deploy this repo (the h-gpt Chainlit agent) to Railway and verify it. Use whenever the user wants to ship/redeploy/push changes to Railway, update the live app, set a Railway env var, or check the deployed app's health. Covers the full runbook — build, deploy, env vars, and post-deploy verification.
---

# Deploy h-gpt to Railway

This project deploys to **Railway** by building its `Dockerfile` remotely. No git
push is required — `railway up` uploads the working directory directly. Secrets
live as Railway variables, never in the image (`.env` is git- and docker-ignored).

## Facts about this deployment

| Thing | Value |
|---|---|
| Railway project | `h-gpt` |
| Railway service | `h-gpt` |
| Live URL | https://h-gpt-production.up.railway.app |
| Logfire dashboard | https://logfire-us.pydantic.dev/code-prophet135/h-gpt |
| Build | the repo `Dockerfile` (Chainlit on `$PORT`, default 8000) |
| Required env vars | `OPENAI_API_KEY`, `LOGFIRE_TOKEN` (both set as Railway variables) |

## Before deploying — preflight

Run these and fix any failure before continuing:

```bash
railway whoami                       # must be logged in; else: railway login (interactive, user runs it)
railway status | grep -i service     # must show a linked service (h-gpt); else see "First-time setup"
```

> **Railway's API is intermittently flaky** (`operation timed out` on
> `backboard.railway.com`). Any `railway` command can fail transiently — retry up
> to 3 times with a short sleep before treating it as a real error.

## Deploy a code change (the normal case)

```bash
railway up --service h-gpt --ci
```

- `--ci` builds + deploys non-interactively and exits when the build finishes
  (instead of tailing logs forever). Wait for `Deploy complete`.
- This is required for **any source change** (Python, Dockerfile, prompt file).

> ⚠️ **Gotcha:** Setting/changing a Railway *variable* triggers a redeploy of the
> **existing image** — it does NOT pick up local code edits. So after editing
> code you must run `railway up`, even if you also changed a variable.

## Verify after every deploy

```bash
# 1. App responds (give it a few seconds to boot; poll up to ~90s)
URL="https://h-gpt-production.up.railway.app"
for i in $(seq 1 12); do
  code=$(curl -s -o /dev/null -w "%{http_code}" --max-time 10 "$URL")
  [ "$code" = "200" ] && { echo "live ✅"; break; }
  echo "attempt $i: HTTP $code"; sleep 8
done

# 2. Confirm it's the Chainlit app, not an error page
curl -s --max-time 10 "$URL" | grep -qi chainlit && echo "Chainlit serving ✅"

# 3. Confirm observability wired up (these lines appear in startup logs)
railway logs --service h-gpt | grep -iE "logfire project url|app is available" | head -3
```

A healthy deploy shows: HTTP 200, `chainlit` in the HTML, a `Logfire project URL:
...` line (proves `LOGFIRE_TOKEN` was detected), and `Your app is available at
http://0.0.0.0:<PORT>`.

## Managing environment variables

Secrets are **set by the user** (so they never pass through chat). Give them the
command rather than running it with a real secret value:

```bash
railway variables --set "NAME=value" --service h-gpt
```

- Setting a variable auto-redeploys the current image. For new *code* that reads a
  new var, follow up with `railway up`.
- List names (never echo secret values): `railway variables --service h-gpt`
- The app fails loudly at startup if `OPENAI_API_KEY` is missing — that's intended.

## First-time setup (only if the project/service doesn't exist yet)

```bash
railway login                                 # interactive — user runs this
railway init --name h-gpt                      # create the project
railway add --service h-gpt                     # create + link an empty service
railway variables --set "OPENAI_API_KEY=..."   # user sets secrets
railway variables --set "LOGFIRE_TOKEN=..."     # optional, enables prod tracing
railway up --service h-gpt --ci                 # build + deploy the Dockerfile
railway domain --service h-gpt                  # generate the public HTTPS URL (one-time)
```

## Rollback

In the Railway dashboard → service `h-gpt` → **Deployments** → pick a previous
successful deployment → **Redeploy**. (There's no stable CLI rollback command;
the dashboard is the reliable path.)

## Notes for the agent running this skill

- Don't `railway login` for the user — it's an interactive browser flow; ask them.
- Don't put secret values into commands you run; hand the user the
  `railway variables --set` line to run themselves.
- Always run the verification block above and report the live URL + log evidence.
- If a deploy succeeds but the URL 502s, check `railway logs` for a startup crash
  (usually a missing env var or a port-binding issue — the Dockerfile must bind
  `--port ${PORT:-8000}`).
