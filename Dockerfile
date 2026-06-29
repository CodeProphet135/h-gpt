FROM python:3.12-slim

# Bring in uv (fast Python package manager).
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Install dependencies first (better layer caching).
COPY pyproject.toml ./
RUN uv sync --no-install-project

# Now the app code.
COPY . .
RUN uv sync

EXPOSE 8000

# -h skips Chainlit's "first run" GitHub auth prompt; bind to all interfaces for Docker.
# Shell form so ${PORT} expands: Railway injects a dynamic PORT; locally we default to 8000.
CMD uv run chainlit run app.py --host 0.0.0.0 --port ${PORT:-8000} -h
