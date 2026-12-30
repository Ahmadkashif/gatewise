"""Place the gate: one dollar limit per kind of action, from how often that kind goes wrong."""
from __future__ import annotations

import json
import math
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

FLOOR = 25.0     # dollars at stake when an action moves no money, such as a change of address
UNDO = 0.25      # an action the agent can put back counts for this share of its amount
PRIOR = 10       # a kind with few records is pulled toward the overall rate, as if 10 more had been seen


def at_stake(row: dict, undo: float = UNDO) -> float:
    return max(float(row["amount"]), FLOOR) * (undo if row["can_undo"] else 1.0)


@dataclass
class Gate:
    rates: dict[str, float]     # chance that this kind of action is wrong
    overall: float              # used for a kind never seen
    cutoff: float               # ask a person when chance x dollars at stake reaches this
    undo: float = UNDO

    def expected_harm(self, row: dict) -> float:
        return self.rates.get(row["action"], self.overall) * at_stake(row, self.undo)

    def ask(self, row: dict) -> bool:
        """A kind of action never seen before always goes to a person."""
        return row["action"] not in self.rates or self.expected_harm(row) >= self.cutoff

    def limit(self, action: str, can_undo: bool) -> float:
        """The dollar amount from which this action needs a person. 0 means always, infinity means never."""
        if action not in self.rates:
            return 0.0
        dollars = self.cutoff / (self.rates[action] * (self.undo if can_undo else 1.0)) if self.rates[action] else math.inf
        return 0.0 if dollars <= FLOOR else dollars

    def save(self, path: Path) -> None:
        Path(path).write_text(json.dumps(asdict(self), indent=1) + "\n", encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "Gate":
        return cls(**json.loads(Path(path).read_text(encoding="utf-8")))


def cutoff_for(scores: list[float], budget: float) -> float:
    """The score that sends about this share of actions to a person."""
    if budget <= 0:
        return math.inf
    ranked = sorted(scores, reverse=True)
    n = min(len(ranked), round(budget * len(ranked)))
    return ranked[n - 1] if n else math.inf


def place(rows: list[dict], budget: float, undo: float = UNDO) -> Gate:
    """Learn the gate from past actions marked right or wrong. `budget` is the share a person can review."""
    if not rows:
        raise ValueError("no past actions to learn from")
    seen, bad = defaultdict(int), defaultdict(int)
    for r in rows:
        seen[r["action"]] += 1
        bad[r["action"]] += bool(r["wrong"])
    overall = sum(bad.values()) / len(rows)
    rates = {a: (bad[a] + PRIOR * overall) / (seen[a] + PRIOR) for a in seen}
    gate = Gate(rates, overall, 0.0, undo)
    gate.cutoff = cutoff_for([gate.expected_harm(r) for r in rows], budget)
    return gate
