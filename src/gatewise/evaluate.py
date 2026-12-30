"""Compare ways to place the gate, always on tasks they did not learn from."""
from __future__ import annotations

import gzip
import json
import random
from collections import defaultdict
from importlib import resources

from .gate import UNDO, at_stake, cutoff_for, place
from .risk import Risk

FOLDS = 5
SEED = 7
WAYS = {
    "gatewise": "A limit for each kind of action",
    "amount": "One dollar limit for everything",
    "kind": "Whole kinds of action",
    "detail": "Limit per kind, plus session details",
    "random": "Random checks",
}


def bundled() -> list[dict]:
    raw = resources.files("gatewise.bundled").joinpath("actions.jsonl.gz").read_bytes()
    return [json.loads(line) for line in gzip.decompress(raw).decode().splitlines()]


def completed(rows: list[dict]) -> list[dict]:
    """Actions the tools refused changed nothing, so no gate is judged on them."""
    return [r for r in rows if not r["failed"]]


def folds(rows: list[dict]) -> dict[str, int]:
    tasks = sorted({r["task"] for r in rows})
    random.Random(SEED).shuffle(tasks)
    return {t: i % FOLDS for i, t in enumerate(tasks)}


def scorers(train: list[dict], undo: float, detail: bool = True) -> dict:
    """For each way, a function that says how much an action deserves a person's time."""
    gate = place(train, 1.0, undo)
    kinds = defaultdict(list)
    for r in train:
        kinds[r["action"]].append(at_stake(r, undo) * r["wrong"])
    mean = {k: sum(v) / len(v) for k, v in kinds.items()}
    out = {"gatewise": gate.expected_harm, "amount": lambda r: r["amount"], "kind": lambda r: mean.get(r["action"], 1e9), "random": lambda r: 0.0}
    if detail:
        risk = Risk().fit(train)
        out["detail"] = lambda r: risk.chance(r) * at_stake(r, undo)
    return out


def held_out(rows: list[dict], budgets: list[float], undo: float = UNDO, detail: bool = True) -> dict[str, dict[float, list[bool]]]:
    """asked[way][budget][i]: would this way have asked a person about action i?"""
    fold = folds(rows)
    rng = random.Random(SEED)
    tie = [rng.random() * 1e-6 for _ in rows]       # equal scores are split at random
    ways = [w for w in WAYS if detail or w != "detail"]
    asked = {w: {b: [False] * len(rows) for b in budgets} for w in ways}
    for k in range(FOLDS):
        learn = [i for i, r in enumerate(rows) if fold[r["task"]] != k]
        test = [i for i, r in enumerate(rows) if fold[r["task"]] == k]
        for way, score in scorers([rows[i] for i in learn], undo, detail).items():
            past = [score(rows[i]) + tie[i] for i in learn]
            now = {i: score(rows[i]) + tie[i] for i in test}
            for b in budgets:
                cut = cutoff_for(past, b)
                for i in test:
                    asked[way][b][i] = now[i] >= cut
    return asked


def totals(rows: list[dict], asked: list[bool], undo: float = UNDO) -> dict[str, float]:
    wrong = [r["wrong"] for r in rows]
    harm = [at_stake(r, undo) * r["wrong"] for r in rows]
    return {"reviews": sum(asked) / len(rows), "harm": sum(h for h, a in zip(harm, asked) if a) / sum(harm),
            "wrong": sum(w for w, a in zip(wrong, asked) if a) / sum(wrong)}


def interval(rows: list[dict], a: list[bool], b: list[bool], undo: float = UNDO, rounds: int = 1000) -> list[float]:
    """95% range for how much more harm way a stops than way b, resampling whole tasks."""
    by = defaultdict(lambda: [0.0, 0.0, 0.0])
    for r, x, y in zip(rows, a, b):
        h = at_stake(r, undo) * r["wrong"]
        t = by[r["task"]]
        t[0] += h
        t[1] += h * x
        t[2] += h * y
    tasks, rng, out = list(by.values()), random.Random(SEED), []
    for _ in range(rounds):
        pick = rng.choices(tasks, k=len(tasks))
        out.append(sum(t[1] - t[2] for t in pick) / sum(t[0] for t in pick))
    out.sort()
    return [out[int(0.025 * rounds)], out[int(0.975 * rounds)]]


def evaluate(rows: list[dict]) -> dict:
    rows = completed(rows)
    budgets = [round(0.05 * i, 2) for i in range(1, 20)]
    asked = held_out(rows, budgets)
    curves = {w: [totals(rows, asked[w][b]) for b in budgets] for w in asked}
    gaps = {str(b): {w: interval(rows, asked["gatewise"][b], asked[w][b]) for w in asked if w != "gatewise"} for b in (0.1, 0.2, 0.3, 0.5)}
    undo = {}
    for u in (0.1, 0.25, 0.5, 1.0):
        x = held_out(rows, [0.2], u, detail=False)
        undo[str(u)] = {w: totals(rows, x[w][0.2], u)["harm"] for w in x}
    hundred = totals(rows, [r["amount"] >= 100 for r in rows])
    return {"actions": len(rows), "wrong": sum(r["wrong"] for r in rows), "tasks": len({r["task"] for r in rows}),
            "sessions": len({r["session"] for r in rows}), "budgets": budgets, "curves": curves, "gaps": gaps, "undo": undo, "hundred_dollar_limit": hundred}
