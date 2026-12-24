"""Shared by tests/test_web_*.py: the built pages and a way to run the page's rules in node. Each is made once."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from functools import cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "src")]

import build  # noqa: E402
import fixtures  # noqa: E402
from rfq_agent import catalog  # noqa: E402
from rfq_agent.pipeline import decide_folder  # noqa: E402

SOURCE = Path(os.environ.get("RFQ_RESULTS", build.DEMO_RESULTS))
REQUESTS = Path(os.environ.get("RFQ_REQUESTS", build.DEMO_REQUESTS))
WORK = Path(tempfile.mkdtemp(prefix="order-desk-"))
HAS_RESULTS = any((SOURCE / "reads").glob("*.json"))
RESULTS = WORK / "results"


@cache
def demo() -> tuple[Path, dict]:
    """The practice requests, decided again from the saved reads, so the page and the engine are of the same age."""
    shutil.copytree(SOURCE / "reads", RESULTS / "reads", dirs_exist_ok=True)
    decide_folder(RESULTS, catalog.load())
    out = WORK / "index.html"
    return out, build.build(RESULTS, REQUESTS, out)


@cache
def states() -> tuple[Path, dict]:
    out = WORK / "states.html"
    return out, build.build(*fixtures.write(WORK / "states"), out)


@cache
def empty() -> Path:
    (WORK / "none").mkdir(exist_ok=True)
    build.build(WORK / "none", WORK / "none", WORK / "empty.html")
    return WORK / "empty.html"


def node(job: str, **data) -> list:
    path = WORK / f"{job}.json"
    path.write_text(json.dumps({"job": job, **data}), encoding="utf-8")
    done = subprocess.run(["node", str(HERE / "parity.mjs"), str(path)], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def make_pdf(quote: dict, name: str = "quote") -> Path:
    source, out = WORK / f"{name}.json", WORK / f"{name}.pdf"
    source.write_text(json.dumps(quote), encoding="utf-8")
    done = subprocess.run(["node", str(HERE / "make_pdf.mjs"), str(source), str(out)], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    return out
