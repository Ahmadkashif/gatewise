"""Chance that an action is wrong: a small logistic regression fitted by Newton steps, no dependencies."""
from __future__ import annotations

import math


def solve(a: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with pivoting."""
    n = len(b)
    m = [row[:] + [y] for row, y in zip(a, b)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(m[r][i]))
        m[i], m[p] = m[p], m[i]
        for r in range(i + 1, n):
            f = m[r][i] / m[i][i]
            if f:
                for c in range(i, n + 1):
                    m[r][c] -= f * m[i][c]
    x = [0.0] * n
    for i in reversed(range(n)):
        x[i] = (m[i][n] - sum(m[i][c] * x[c] for c in range(i + 1, n))) / m[i][i]
    return x


def features(r: dict) -> dict[str, float]:
    """What is known at the moment the agent asks to act."""
    return {
        "action:" + r["action"]: 1.0,
        "agent:" + r["agent"]: 1.0,
        "larger amount": math.log1p(r["amount"]) / 7,
        "more items or people in one action": math.log(r["parts"]),
        "more changes already made": math.log1p(r["changes_before"]),
        "same record changed before": float(r["same_record_before"]),
        "earlier tool errors": math.log1p(r["errors_before"]),
        "longer conversation": math.log1p(r["turns"]),
        "more tool calls so far": math.log1p(r["step"]),
        "uses an id nobody mentioned": float(r["unseen_ids"] > 0),
        "customer did not just say yes": float(not r["user_said_yes"]),
        "long last message from the customer": math.log1p(r["user_words"]) / 3,
    }


class Risk:
    def fit(self, rows: list[dict], penalty: float = 3.0, steps: int = 12) -> "Risk":
        xs = [features(r) for r in rows]
        ys = [float(r["wrong"]) for r in rows]
        self.names = sorted({k for x in xs for k in x})
        self.mean = {k: sum(x.get(k, 0) for x in xs) / len(xs) for k in self.names}
        x = [[1.0] + [f.get(k, 0) - self.mean[k] for k in self.names] for f in xs]
        n = len(self.names) + 1
        w = [0.0] * n
        for _ in range(steps):
            grad = [-penalty * v if i else 0.0 for i, v in enumerate(w)]
            hess = [[(penalty if i else 1e-9) if i == j else 0.0 for j in range(n)] for i in range(n)]
            for row, y in zip(x, ys):
                p = _sigmoid(sum(a * b for a, b in zip(w, row)))
                v = p * (1 - p)
                for i, a in enumerate(row):
                    grad[i] += (y - p) * a
                    va, hi = v * a, hess[i]
                    for j in range(i + 1):
                        hi[j] += va * row[j]
            for i in range(n):
                for j in range(i):
                    hess[j][i] = hess[i][j]
            step = solve(hess, grad)
            w = [a + b for a, b in zip(w, step)]
            if max(map(abs, step)) < 1e-6:
                break
        self.base, self.weights = w[0], dict(zip(self.names, w[1:]))
        return self

    def parts(self, row: dict) -> dict[str, float]:
        f = features(row)
        return {k: self.weights[k] * (f.get(k, 0) - self.mean[k]) for k in self.names}

    def chance(self, row: dict) -> float:
        return _sigmoid(self.base + sum(self.parts(row).values()))


def _sigmoid(z: float) -> float:
    return 1 / (1 + math.exp(-max(-35.0, min(35.0, z))))
