from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

from . import demo, evaluate
from .gate import UNDO, Gate, place

FIELDS = ("action", "amount", "can_undo")


def read(path: Path, need=FIELDS) -> list[dict]:
    rows = []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            row = json.loads(line)
            missing = [f for f in need if f not in row]
            if missing:
                raise ValueError(f"{path} line {n} has no {', '.join(missing)}")
            rows.append(row)
    return rows


def dollars(x: float) -> str:
    return "always ask" if x == 0 else "never ask" if math.isinf(x) else f"ask from ${x:,.0f}"


def cmd_place(a) -> int:
    rows = read(a.log, (*FIELDS, "wrong")) if a.log else evaluate.completed(evaluate.bundled())
    if not 0 <= a.reviews <= 1:
        raise ValueError("--reviews is a share between 0 and 1")
    gate = place(rows, a.reviews, a.undo)
    undo = {r["action"]: r["can_undo"] for r in rows}
    print(f"{'action':34}{'went wrong':>12}   gate")
    for k in sorted(gate.rates, key=lambda k: gate.limit(k, undo[k])):
        print(f"{k:34}{gate.rates[k]:>12.0%}   {dollars(gate.limit(k, undo[k]))}")
    print(f"\nOn these past actions, a person would have checked {sum(map(gate.ask, rows)) / len(rows):.0%}.")
    if a.save:
        gate.save(a.save)
        print(f"Saved {a.save}")
    return 0


def cmd_ask(a) -> int:
    gate = Gate.load(a.gate)
    row = {"action": a.action, "amount": a.amount, "can_undo": a.can_undo}
    ask = gate.ask(row)
    why = "this kind of action has no record yet" if a.action not in gate.rates else f"expected harm ${gate.expected_harm(row):,.0f}, gate at ${gate.cutoff:,.0f}"
    print(f"{'ASK A PERSON' if ask else 'GO AHEAD'}: {why}")
    return 3 if ask else 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="gatewise", description="Decide which actions of an AI agent a person should approve first.")
    sub = p.add_subparsers(required=True)
    s = sub.add_parser("place", help="learn the gate from past actions marked right or wrong")
    s.add_argument("log", type=Path, nargs="?", help="JSON lines with action, amount, can_undo, wrong (default: the bundled sessions)")
    s.add_argument("--reviews", type=float, default=0.2, help="share of actions a person can check")
    s.add_argument("--undo", type=float, default=UNDO, help="how much an action counts if the agent can put it back")
    s.add_argument("--save", type=Path)
    s.set_defaults(run=cmd_place)
    s = sub.add_parser("ask", help="should this action wait for a person? exit code 3 means yes")
    s.add_argument("gate", type=Path)
    s.add_argument("--action", required=True)
    s.add_argument("--amount", type=float, required=True)
    s.add_argument("--can-undo", action="store_true")
    s.set_defaults(run=cmd_ask)
    s = sub.add_parser("evaluate", help="full held-out comparison as JSON")
    s.set_defaults(run=lambda a: print(json.dumps(evaluate.evaluate(evaluate.bundled()), indent=1)) or 0)
    s = sub.add_parser("demo", help="compare gates on recorded sessions and write demo/index.html (offline)")
    s.add_argument("--out", type=Path, default=Path("demo/index.html"))
    s.set_defaults(run=lambda a: print(demo.run(a.out)) or 0)
    a = p.parse_args(argv)
    try:
        return a.run(a)
    except (OSError, ValueError, TypeError) as e:
        print(f"gatewise: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
