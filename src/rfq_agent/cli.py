"""Command line.

  python -m rfq_agent.cli run <folder of .eml> --out <dir> [--model sonnet] [--workers 4]
  python -m rfq_agent.cli decide <dir>
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

from . import catalog
from .memory import Memory
from .model_client import ClaudeCliClient, StopRun
from .pipeline import decide_folder, read_folder


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="rfq-agent", description="Price requests in, checked draft quotes out")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="read every .eml in a folder with AI, then decide")
    run.add_argument("inbox", type=Path)
    run.add_argument("--out", type=Path, required=True)
    run.add_argument("--model", default="sonnet")
    run.add_argument("--workers", type=int, default=4)
    decide = commands.add_parser("decide", help="decide again from the saved reads, without AI")
    decide.add_argument("out", type=Path)
    for command in (run, decide):
        command.add_argument("--memory", type=Path, help="JSON file with remembered choices")
    args = parser.parse_args(argv)

    if args.command == "run":
        if not any(args.inbox.glob("*.eml")):
            print(f"No .eml files in {args.inbox}", file=sys.stderr)
            return 1
        try:
            done = read_folder(args.inbox, args.out, ClaudeCliClient(args.model), args.workers, lambda text: print(f"  {text}", flush=True))
        except StopRun as e:
            print(f"STOPPED: the login failed or a usage limit is reached. {e}\nFinished reads are kept. Run the same command again later.",
                  file=sys.stderr)
            return 2
        print(f"Read {done['read']}, skipped {done['skipped']} that already had a good read.")
    results = decide_folder(args.out, catalog.load(), Memory.load(args.memory) if args.memory else None)
    _summary(results)
    return 0


def _summary(results: list[dict]) -> None:
    lines = Counter(l["decision"] for r in results for l in r["lines"])
    status = Counter(r["status"] for r in results)
    print(f"{len(results)} requests: {dict(sorted(status.items()))}")
    print(f"{sum(lines.values())} lines: {dict(sorted(lines.items()))}")
    print(f"AI: {sum(r['read_meta']['calls'] for r in results)} reads, {sum(r['read_meta']['seconds'] for r in results):.0f} s, "
          f"${sum(r['read_meta']['cost_usd'] for r in results):.2f} API-equivalent")


if __name__ == "__main__":
    raise SystemExit(main())
