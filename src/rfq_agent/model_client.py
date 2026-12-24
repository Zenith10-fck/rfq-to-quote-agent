"""The only place that talks to a model.

`ClaudeCliClient` calls the Claude Code CLI in print mode (`claude -p`) on the user's own
subscription: no API key. Each call runs in a folder that holds only the page pictures of one
request, in restricted mode, with only the `Read` tool, or with no tool at all when there is no
picture. The model cannot run code, write files or reach the network, whatever a request says.

`FakeClient` replays stored answers for the offline tests. Its output is never a result.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

GIT_BASH = r"C:\Program Files\Git\bin\bash.exe"   # not the WSL bash, which drops env vars
_STOP = re.compile(r"(?i)log ?in|/login|authenticat|unauthori[sz]ed|oauth|invalid api key|credit balance|usage limit|limit reached|"
                   r"hit your .{0,20}limit|out of .{0,20}usage|\b401\b|\b403\b")


class StopRun(Exception):
    """The login failed or a usage limit is reached. Every next call would fail too."""


@dataclass
class ModelResult:
    ok: bool
    output: dict | None = None
    error: str | None = None
    seconds: float = 0.0
    cost_usd: float = 0.0              # API-equivalent cost reported by the CLI
    model: list[str] = field(default_factory=list)
    attempts: int = 1
    stop: bool = False                 # login or usage limit

    def meta(self) -> dict:
        return {"ok": self.ok, "error": self.error, "seconds": round(self.seconds, 1), "cost_usd": round(self.cost_usd, 6),
                "model": self.model, "attempts": self.attempts}


class ModelClient(Protocol):
    def ask(self, request_id: str, read_no: int, workdir: Path, system: str, user: str, schema: dict, with_files: bool) -> ModelResult: ...


def check_schema(value, schema: dict, path: str = "$") -> list[str]:
    """Small JSON-schema check for the subset docs/extract.schema.json uses. The CLI already enforces
    the schema; this is the second lock, because model output is untrusted."""
    types = schema.get("type")
    types = [types] if isinstance(types, str) else (types or [])
    py = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}
    if types and not any(isinstance(value, py[t]) for t in types):
        return [f"{path}: expected {'/'.join(types)}"]
    errs: list[str] = []
    if "enum" in schema and value not in schema["enum"]:
        errs.append(f"{path}: not one of {schema['enum']}")
    if isinstance(value, dict):
        props = schema.get("properties", {})
        errs += [f"{path}.{k}: missing" for k in schema.get("required", []) if k not in value]
        if schema.get("additionalProperties") is False:
            errs += [f"{path}.{k}: not allowed" for k in value if k not in props]
        for k, sub in props.items():
            if k in value:
                errs += check_schema(value[k], sub, f"{path}.{k}")
    if isinstance(value, list) and "items" in schema:
        for i, item in enumerate(value):
            errs += check_schema(item, schema["items"], f"{path}[{i}]")
    return errs


def parse_cli_output(stdout: str, stderr: str, schema: dict) -> ModelResult:
    try:
        data = json.loads(stdout)
    except ValueError:
        message = (stderr or stdout or "no output").strip()[:300]
        return ModelResult(False, error=f"no JSON from the CLI: {message}", stop=bool(_STOP.search(message)))
    res = ModelResult(False, cost_usd=data.get("total_cost_usd") or 0.0, model=list((data.get("modelUsage") or {}).keys()))
    out = data.get("structured_output")
    if out is None:
        message = str(data.get("result"))
        try:
            out = json.loads(message)
        except ValueError:
            res.error = f"no structured output: {message[:200]}"
            res.stop = bool(data.get("is_error") and _STOP.search(message))
            return res
    errs = check_schema(out, schema)
    res.output = out
    res.ok, res.error = not errs, ("schema: " + "; ".join(errs[:5])) if errs else None
    return res


class ClaudeCliClient:
    def __init__(self, model: str = "sonnet", timeout: int = 600, retries: int = 1):
        self.model = model
        self.timeout = timeout
        self.retries = retries

    def ask(self, request_id, read_no, workdir, system, user, schema, with_files) -> ModelResult:
        seconds = cost = 0.0
        for attempt in range(1, self.retries + 2):
            res = self._once(workdir, system, user, schema, with_files)
            seconds, cost = seconds + res.seconds, cost + res.cost_usd
            res.seconds, res.cost_usd, res.attempts = seconds, cost, attempt
            if res.stop:
                raise StopRun(res.error)
            if res.ok:
                break
        return res

    def _once(self, workdir: Path, system: str, user: str, schema: dict, with_files: bool) -> ModelResult:
        tools = '--tools "Read" --allowedTools "Read"' if with_files else '--tools ""'
        cmd = [GIT_BASH if os.path.exists(GIT_BASH) else "bash", "-c",
               f'claude -p --output-format json --model "$RFQ_MODEL" --system-prompt "$RFQ_SYSTEM" --restricted --safe-mode {tools} '
               '--strict-mcp-config --no-session-persistence --json-schema "$RFQ_SCHEMA"']
        flat = {k: v for k, v in schema.items() if k not in ("$schema", "title")}
        env = dict(os.environ, RFQ_MODEL=self.model, RFQ_SYSTEM=system, RFQ_SCHEMA=json.dumps(flat))
        start = time.time()
        try:
            p = subprocess.run(cmd, cwd=workdir, env=env, input=user, capture_output=True, text=True, timeout=self.timeout, encoding="utf-8")
        except subprocess.TimeoutExpired:
            return ModelResult(False, error="timeout", seconds=time.time() - start)
        res = parse_cli_output(p.stdout, p.stderr, schema)
        res.seconds = time.time() - start
        return res


class FakeClient:
    """Replays answers: {(request_id, read_no): dict}. Read 2 falls back to read 1."""

    def __init__(self, answers: dict):
        self.answers = answers
        self.calls: list[tuple[str, int, bool]] = []
        self.prompts: list[str] = []

    def ask(self, request_id, read_no, workdir, system, user, schema, with_files) -> ModelResult:
        self.calls.append((request_id, read_no, with_files))
        self.prompts.append(user)
        out = self.answers.get((request_id, read_no), self.answers.get((request_id, 1)))
        if isinstance(out, Exception):
            raise out
        if out is None:
            return ModelResult(False, error="no stored answer")
        errs = check_schema(out, schema)
        return ModelResult(not errs, out, "; ".join(errs[:5]) or None, model=["fake"])
