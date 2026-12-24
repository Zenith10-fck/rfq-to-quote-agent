"""Asks the model to copy the request into fields. The answer is untrusted and is checked in evidence.py."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from .catalog import ROOT
from .intake import Request, second_look
from .model_client import ModelClient, ModelResult

SYSTEM_PROMPT = (ROOT / "prompts" / "read.md").read_text(encoding="utf-8")
SCHEMA = json.loads((ROOT / "docs" / "extract.schema.json").read_text(encoding="utf-8"))
_SOURCE_TITLES = {"body": "EMAIL TEXT", "pdf": "ATTACHED PDF", "excel": "ATTACHED SPREADSHEET"}


def user_prompt(request: Request, picture_files: list[str]) -> str:
    parts = [f"Subject: {request.subject}", f"From: {request.sender}"]
    for s in request.sources:
        if s.kind == "image" or not s.text:
            continue
        title = f"{_SOURCE_TITLES[s.kind]} ({s.name}{f', page {s.page}' if s.page else ''})"
        parts.append(f"BEGIN {title}\n{s.text}\nEND {title}")
    if picture_files:
        listed = "\n".join(f"- {f}: {name}" for f, name in zip(picture_files, request.image_names))
        parts.append(f"Picture files to open with the Read tool:\n{listed}")
    parts.append("Return the request as JSON.")
    return "\n\n".join(parts)


def read(request: Request, client: ModelClient) -> list[ModelResult]:
    """One read, or two separate reads when there is a photo or a scan."""
    results = [_read_once(request, client, 1)]
    if request.needs_two_reads and results[0].ok:
        results.append(_read_once(request, client, 2))
    return results


def _read_once(request: Request, client: ModelClient, read_no: int) -> ModelResult:
    with tempfile.TemporaryDirectory(prefix="rfq-read-") as folder:
        files = []
        for i, png in enumerate(request.images, start=1):
            files.append(f"page-{i}.png")
            Path(folder, files[-1]).write_bytes(png if read_no == 1 else second_look(png))
        return client.ask(request.id, read_no, Path(folder), SYSTEM_PROMPT, user_prompt(request, files), SCHEMA, bool(files))
