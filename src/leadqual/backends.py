"""Two ways to run the same model call: the Anthropic API, or the local Claude Code CLI.

Both receive the identical system prompt, user message and JSON schema, and both return
the parsed JSON object. The scorer does not know which one it talks to.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from typing import Any, Protocol

import anthropic


class BackendError(RuntimeError):
    """The model call failed or returned something unusable. The lead goes to a human."""


class Backend(Protocol):
    name: str
    model: str

    def complete(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]: ...


class AnthropicBackend:
    """Production path: the official SDK with structured output (output_config.format)."""

    name = "anthropic"

    def __init__(self, model: str, effort: str = "low", client: anthropic.Anthropic | None = None) -> None:
        self.model = model
        self.effort = effort
        # The zero-argument client reads ANTHROPIC_API_KEY or an `ant auth login` profile.
        self.client = client or anthropic.Anthropic(timeout=60.0, max_retries=2)

    def complete(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
        try:
            response = self.client.beta.messages.create(
                model=self.model,
                max_tokens=4096,  # thinking counts toward this; the JSON itself is ~300 tokens
                # The system prompt is the same for every lead, so cache it.
                system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
                messages=[{"role": "user", "content": user}],
                # Thinking is always on for this model; effort sets how much. A classifier
                # needs little, and "low" keeps latency and cost down.
                output_config={"effort": self.effort,
                               "format": {"type": "json_schema", "schema": schema}},
                # If a safety classifier declines, retry on the recommended fallback model.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except anthropic.RateLimitError as exc:
            raise BackendError("rate limited after retries") from exc
        except anthropic.APIStatusError as exc:
            raise BackendError(f"API error {exc.status_code}") from exc
        except anthropic.APIConnectionError as exc:
            raise BackendError("could not reach the API") from exc

        if response.stop_reason == "refusal":
            raise BackendError("the model declined to score this lead")
        if response.stop_reason == "max_tokens":
            raise BackendError("the answer was cut off by max_tokens")
        text = next((block.text for block in response.content if block.type == "text"), None)
        if text is None:
            raise BackendError("no text block in the response")
        return json.loads(text)  # structured output guarantees valid JSON here


class ClaudeCodeBackend:
    """Runs the same prompt and schema through `claude -p` (Claude Code CLI).

    Used for the evaluation on a machine without an API key. It is not the production path.
    """

    name = "claude-code"

    def __init__(self, model: str, effort: str = "low", timeout_s: float = 180.0) -> None:
        self.model = model
        self.effort = effort
        self.timeout_s = timeout_s
        self.executable = shutil.which("claude") or "claude"

    def build_command(self, system: str, schema: dict[str, Any]) -> list[str]:
        return [
            self.executable, "-p",
            "--model", self.model,
            "--effort", self.effort,
            "--system-prompt", system,  # replaces Claude Code's own system prompt
            "--json-schema", json.dumps(schema),
            "--output-format", "json",
            "--tools", "",  # no tools at all: the model can only answer
            "--strict-mcp-config",  # no MCP servers
            "--setting-sources", "",  # ignore user, project and local settings
            "--disable-slash-commands",  # no skills
            "--no-session-persistence",
        ]

    def complete(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
        # Run from an empty temp folder so no project CLAUDE.md is picked up.
        with tempfile.TemporaryDirectory(prefix="leadqual_") as workdir:
            try:
                proc = subprocess.run(
                    self.build_command(system, schema), input=user, cwd=workdir,
                    capture_output=True, text=True, encoding="utf-8", timeout=self.timeout_s,
                )
            except subprocess.TimeoutExpired as exc:
                raise BackendError(f"claude CLI timed out after {self.timeout_s:.0f}s") from exc
        if proc.returncode != 0:
            raise BackendError(f"claude CLI exit {proc.returncode}: {proc.stderr.strip()[:300]}")
        try:
            envelope = json.loads(proc.stdout)
        except json.JSONDecodeError as exc:
            raise BackendError("claude CLI did not return JSON") from exc
        output = envelope.get("structured_output")
        if envelope.get("is_error") or not isinstance(output, dict):
            raise BackendError(f"claude CLI error: {str(envelope.get('result'))[:300]}")
        return output
