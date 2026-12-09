"""Backends with their outside world replaced: no API call, no CLI process."""

import json
import subprocess
from types import SimpleNamespace

import pytest

from leadqual.backends import AnthropicBackend, BackendError, ClaudeCodeBackend
from leadqual.scorer import SCORE_SCHEMA

from .conftest import model_answer


class FakeMessages:
    def __init__(self, response):
        self.response = response
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        return self.response


def fake_client(stop_reason="end_turn", text=None):
    blocks = [SimpleNamespace(type="thinking", thinking=""),
              SimpleNamespace(type="text", text=text or json.dumps(model_answer()))]
    messages = FakeMessages(SimpleNamespace(stop_reason=stop_reason, content=blocks))
    return SimpleNamespace(beta=SimpleNamespace(messages=messages)), messages


def test_anthropic_backend_sends_schema_and_effort():
    client, messages = fake_client()
    out = AnthropicBackend("claude-opus-5-5", "low", client=client).complete("SYS", "USER", SCORE_SCHEMA)
    assert out["tier"] == "hot"
    kw = messages.kwargs
    assert kw["model"] == "claude-opus-5-5"
    assert kw["output_config"] == {"effort": "low", "format": {"type": "json_schema", "schema": SCORE_SCHEMA}}
    assert kw["system"][0]["text"] == "SYS" and kw["messages"][0]["content"] == "USER"
    assert "thinking" not in kw  # always adaptive on this model; effort is the control


def test_anthropic_backend_refusal_raises():
    client, _ = fake_client(stop_reason="refusal")
    with pytest.raises(BackendError, match="declined"):
        AnthropicBackend("m", client=client).complete("s", "u", SCORE_SCHEMA)


def test_claude_code_command_disables_tools_and_settings():
    cmd = ClaudeCodeBackend("claude-opus-5-5", "low").build_command("SYS", SCORE_SCHEMA)
    assert cmd[cmd.index("--system-prompt") + 1] == "SYS"
    assert json.loads(cmd[cmd.index("--json-schema") + 1]) == SCORE_SCHEMA
    assert cmd[cmd.index("--tools") + 1] == "" and cmd[cmd.index("--setting-sources") + 1] == ""
    assert "--strict-mcp-config" in cmd and cmd[cmd.index("--model") + 1] == "claude-opus-5-5"


def test_claude_code_parses_structured_output(monkeypatch):
    seen = {}

    def fake_run(cmd, **kwargs):
        seen.update(kwargs)
        envelope = {"is_error": False, "structured_output": model_answer(), "result": "..."}
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(envelope), stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    out = ClaudeCodeBackend("m").complete("SYS", "USER", SCORE_SCHEMA)
    assert out["score"] == 90
    assert seen["input"] == "USER"  # the lead goes through stdin


def test_claude_code_error_raises(monkeypatch):
    def fake_run(cmd, **kwargs):
        envelope = {"is_error": True, "result": "Not logged in"}
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(envelope), stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(BackendError, match="Not logged in"):
        ClaudeCodeBackend("m").complete("s", "u", SCORE_SCHEMA)
