#!/usr/bin/env bash
# install.sh — one-shot setup for h-gpt.
#
# Asks for your API keys, writes them to .env, then builds and runs the app in
# Docker — so the only thing you need installed is Docker itself.
#
# Usage:  ./install.sh

set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

bold() { printf '\033[1m%s\033[0m\n' "$1"; }

bold "h-gpt setup"
echo "This asks for your API keys, writes .env, and starts the app in Docker."
echo

# --- 1. Ensure Docker (with Compose) is installed — we don't run anything on the host. ---
OS="$(uname -s)"

install_docker_macos() {
  if command -v brew >/dev/null 2>&1; then
    echo "Docker not found — installing Docker Desktop via Homebrew..."
    brew install --cask docker
    echo
    echo "Docker Desktop is installed but needs to be launched once (it requires the"
    echo "Mac app to run, which a script can't do on your behalf)."
    open -a Docker 2>/dev/null || true
  else
    echo "Docker not found, and Homebrew isn't installed to fetch it automatically." >&2
    echo "Install Docker Desktop manually: https://docs.docker.com/desktop/install/mac-install/" >&2
    exit 1
  fi
}

install_docker_linux() {
  echo "Docker not found — installing it via the official convenience script..."
  echo "(this runs 'sudo sh', so you may be prompted for your password)"
  curl -fsSL https://get.docker.com | sudo sh
  # Recent versions of this script also install the Compose plugin; if not, try directly.
  if ! docker compose version >/dev/null 2>&1; then
    sudo apt-get install -y docker-compose-plugin 2>/dev/null || true
  fi
  if ! getent group docker >/dev/null 2>&1 || ! id -nG "$USER" | grep -qw docker; then
    sudo usermod -aG docker "$USER" 2>/dev/null || true
    echo "Added $USER to the 'docker' group — log out and back in (or run 'newgrp docker') for it to take effect."
  fi
}

if ! command -v docker >/dev/null 2>&1; then
  case "$OS" in
    Darwin) install_docker_macos ;;
    Linux) install_docker_linux ;;
    *)
      echo "Docker is required but wasn't found, and this script doesn't know how to" >&2
      echo "install it on '$OS'. Install it manually: https://docs.docker.com/get-docker/" >&2
      exit 1
      ;;
  esac
fi

if ! command -v docker >/dev/null 2>&1; then
  echo "Docker still isn't on PATH after attempting to install it. Open a new terminal" >&2
  echo "(or finish the Docker Desktop install/launch) and re-run this script." >&2
  exit 1
fi

if ! docker compose version >/dev/null 2>&1; then
  echo "Docker is installed but the 'compose' plugin isn't available. It ships with" >&2
  echo "modern Docker Desktop/Engine — try updating Docker, or see:" >&2
  echo "https://docs.docker.com/compose/install/" >&2
  exit 1
fi

if ! docker info >/dev/null 2>&1; then
  echo "Docker is installed but the daemon isn't running." >&2
  if [ "$OS" = "Darwin" ]; then
    echo "Launching Docker Desktop — wait for it to finish starting, then re-run this script." >&2
    open -a Docker 2>/dev/null || true
  else
    echo "Start it (e.g. 'sudo systemctl start docker') and re-run this script." >&2
  fi
  exit 1
fi

echo "docker: $(docker --version)"
echo

# --- 2. Collect environment variables ---
ENV_FILE=".env"
EXISTING_OPENAI_KEY=""
EXISTING_LOGFIRE_TOKEN=""
if [ -f "$ENV_FILE" ]; then
  EXISTING_OPENAI_KEY=$(grep -m1 '^OPENAI_API_KEY=' "$ENV_FILE" 2>/dev/null | cut -d= -f2- || true)
  EXISTING_LOGFIRE_TOKEN=$(grep -m1 '^LOGFIRE_TOKEN=' "$ENV_FILE" 2>/dev/null | cut -d= -f2- || true)
  echo "Found an existing .env — press Enter on a prompt to keep its current value."
  echo
fi

# $1 = prompt text, $2 = existing value (may be empty). Prints the chosen value.
prompt_secret() {
  local prompt_text="$1" existing="$2" value=""
  if [ -n "$existing" ]; then
    read -rsp "$prompt_text [Enter = keep existing]: " value
    echo >&2
    [ -z "$value" ] && value="$existing"
  else
    read -rsp "$prompt_text: " value
    echo >&2
  fi
  printf '%s' "$value"
}

# Required: OPENAI_API_KEY — the app won't start without it.
OPENAI_API_KEY="$(prompt_secret "OpenAI API key (required — https://platform.openai.com/api-keys)" "$EXISTING_OPENAI_KEY")"
while [ -z "$OPENAI_API_KEY" ]; do
  echo "An OpenAI API key is required — the app can't call the model without it."
  OPENAI_API_KEY="$(prompt_secret "OpenAI API key (required)" "")"
done

# Optional: LOGFIRE_TOKEN — without it, traces just print to the console.
echo
echo "Logfire token is optional. Without it, traces print to your console instead of"
echo "a dashboard. Get one at https://logfire.pydantic.dev -> Project Settings -> Write tokens."
LOGFIRE_TOKEN="$(prompt_secret "Logfire write token (optional, Enter to skip)" "$EXISTING_LOGFIRE_TOKEN")"

# --- 3. Write .env ---
{
  echo "OPENAI_API_KEY=$OPENAI_API_KEY"
  echo "AGENT_MODEL=gpt-4o-mini"
  echo "AGENT_MAX_TOOL_ITERATIONS=5"
  if [ -n "$LOGFIRE_TOKEN" ]; then
    echo "LOGFIRE_TOKEN=$LOGFIRE_TOKEN"
  fi
} > "$ENV_FILE"
echo
echo "Wrote $ENV_FILE"

# --- 4. Build and launch in Docker ---
echo
bold "Building and starting the app in Docker..."
echo "Press Ctrl+C to stop."
exec docker compose up --build
