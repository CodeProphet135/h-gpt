"""Loads the system prompt from a versioned markdown file.

The prompt lives in `prompts/system_prompt.md` with a YAML frontmatter block that
carries a semver `version`. Keeping the prompt in its own file (not in code) means
you can edit and version it independently, and we log the version on every run.
"""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel

# prompts/ lives next to the project root (one level up from this package).
PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "system_prompt.md"


class SystemPrompt(BaseModel):
    version: str
    name: str
    body: str


def load_system_prompt(path: Path = PROMPT_PATH) -> SystemPrompt:
    raw = path.read_text(encoding="utf-8")

    # Split the leading `---\n ... \n---\n` frontmatter from the body.
    if not raw.startswith("---"):
        raise ValueError(f"Prompt file {path} is missing its YAML frontmatter header.")
    _, frontmatter, body = raw.split("---", 2)
    meta = yaml.safe_load(frontmatter) or {}

    return SystemPrompt(
        version=str(meta.get("version", "0.0.0")),
        name=str(meta.get("name", "system")),
        body=body.strip(),
    )
