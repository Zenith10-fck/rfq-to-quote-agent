"""Writes the request files and their answer keys.

  python test-set/generator/cli.py dev
  python test-set/generator/cli.py exam --seed <freeze commit> --out test-set/exam1 --prefix ex1
  python test-set/generator/cli.py exam --pool 2 --seed <freeze commit> --out test-set/exam2 --prefix ex2

--pool picks the wording. Pools 1 and 2 made exams 1 and 2 and are only there to build those again
(pool 1 keeps one known error, two lines). Pool 3 is for a rehearsal, pool 4 for exam 3.

The exam command prints counts only. Run it once, after the code is frozen.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_key  # noqa: E402
from core import ROOT, write_set  # noqa: E402

DEV = ROOT / "test-set" / "dev"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("dev")
    d.add_argument("--out", type=Path, default=DEV)
    e = sub.add_parser("exam")
    e.add_argument("--seed", required=True)
    e.add_argument("--pool", type=int, choices=[1, 2, 3, 4], default=1)
    e.add_argument("--out", type=Path, required=True)
    e.add_argument("--prefix", required=True)
    args = ap.parse_args(argv)
    if args.cmd == "exam" and args.out.exists() and any(args.out.iterdir()):
        raise SystemExit("the output folder is not empty; an exam set is never written over")
    if args.cmd == "dev":
        import dev_set
        write_set(dev_set.requests(), args.out, "dev")
    else:
        import exam_set
        write_set(exam_set.requests(args.seed, args.pool), args.out, args.prefix)
    errors, counts = check_key.check_set(args.out)
    print(f"{sum(counts['format'].values())} requests, {counts['lines']['total']} lines")
    for name in ("format", "decision"):
        print(f"{name}: " + ", ".join(f"{k} {v}" for k, v in sorted(counts[name].items())))
    print(f"key errors: {len(errors)}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
