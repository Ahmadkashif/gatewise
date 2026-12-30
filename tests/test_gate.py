import json
import math
import random
import re
import socket
from collections import Counter

import pytest

from gatewise import cli
from gatewise.evaluate import bundled, completed, evaluate, folds, held_out, totals
from gatewise.gate import FLOOR, Gate, at_stake, cutoff_for, place
from gatewise.risk import Risk, solve


def row(action="refund", amount=100.0, wrong=False, can_undo=False):
    return {"action": action, "amount": amount, "wrong": wrong, "can_undo": can_undo}


def made_up(n=2000, seed=1):
    """Made-up log: refunds go wrong 5% of the time, rebookings 50%, with the same amounts."""
    rng = random.Random(seed)
    return [row(a, rng.uniform(10, 1000), rng.random() < p) for _ in range(n // 2) for a, p in (("refund", 0.05), ("rebook", 0.5))]


@pytest.fixture(scope="module")
def result():
    return evaluate(bundled())


def test_a_kind_that_fails_more_gets_a_lower_limit():
    g = place(made_up(), 0.2)
    assert g.limit("rebook", False) < g.limit("refund", False) / 3


def test_an_action_that_can_be_undone_gets_a_higher_limit():
    g = place(made_up(), 0.2)
    assert g.limit("rebook", True) == pytest.approx(4 * g.limit("rebook", False))


@pytest.mark.parametrize("budget", [0.05, 0.2, 0.5, 0.9])
def test_the_gate_keeps_to_the_review_budget(budget):
    rows = made_up()
    assert sum(map(place(rows, budget).ask, rows)) / len(rows) == pytest.approx(budget, abs=0.01)


def test_no_budget_and_full_budget():
    rows = made_up()
    assert not any(map(place(rows, 0).ask, rows)) and all(map(place(rows, 1).ask, rows))
    assert cutoff_for([], 0.5) == math.inf


def test_an_unknown_kind_always_goes_to_a_person():
    g = place(made_up(), 0.0)
    assert g.ask(row("delete account", 0)) and g.limit("delete account", False) == 0


def test_a_kind_with_two_clean_records_is_not_trusted_fully():
    g = place(made_up() + [row("wire transfer", 100)] * 2, 0.2)
    assert g.rates["wire transfer"] > 0.2


def test_limit_and_decision_agree():
    g = place(completed(bundled()), 0.3)
    for r in completed(bundled()):
        limit = g.limit(r["action"], r["can_undo"])
        if abs(r["amount"] - limit) > 0.01:
            assert g.ask(r) == (max(r["amount"], FLOOR) >= limit)


def test_money_free_actions_still_count():
    assert at_stake(row(amount=0)) == FLOOR


def test_saved_gate_answers_the_same(tmp_path):
    g = place(made_up(), 0.2)
    g.save(tmp_path / "g.json")
    assert Gate.load(tmp_path / "g.json") == g


def test_solver_and_risk_fit():
    assert solve([[0, 2], [3, 1]], [4, 5]) == pytest.approx([1, 2])
    rows = completed(bundled())
    m = Risk().fit(rows)
    assert sum(map(m.chance, rows)) == pytest.approx(sum(r["wrong"] for r in rows), rel=0.01)    # fitted chances add up


def test_no_task_is_both_learned_from_and_judged():
    rows = completed(bundled())
    f = folds(rows)
    assert set(f) == {r["task"] for r in rows} and set(Counter(f.values())) == set(range(5))
    # Changing the outcome of one task must not change what is asked about that same task.
    task = rows[0]["task"]
    other = [{**r, "wrong": not r["wrong"]} if r["task"] == task else r for r in rows]
    a, b = held_out(rows, [0.2], detail=False), held_out(other, [0.2], detail=False)
    same = [i for i, r in enumerate(rows) if r["task"] == task]
    for way in a:
        assert [a[way][0.2][i] for i in same] == [b[way][0.2][i] for i in same]


def test_totals_by_hand():
    rows = [row(amount=100, wrong=True), row(amount=300, wrong=True), row(amount=50)]
    assert totals(rows, [False, True, False]) == {"reviews": 1 / 3, "harm": 0.75, "wrong": 0.5}


def test_reported_results(result):
    i = result["budgets"].index(0.2)
    c = {w: v[i] for w, v in result["curves"].items()}
    assert c["gatewise"]["harm"] > c["kind"]["harm"] + 0.3 and c["gatewise"]["harm"] > c["random"]["harm"] + 0.3
    assert abs(c["gatewise"]["reviews"] - 0.2) < 0.03
    low, high = result["gaps"]["0.2"]["amount"]
    assert low < 0 < high       # not clearly better than one tuned limit at this budget, and the page says so
    assert result["undo"]["1.0"]["gatewise"] < result["undo"]["1.0"]["amount"] + 0.01


def test_labels_match_the_benchmarks_own_check():
    from importlib import resources
    check = json.loads(resources.files("gatewise.bundled").joinpath("label_check.json").read_text())
    assert check["replay agrees with it"] / check["sessions with a recorded state check"] > 0.995


def test_demo_offline(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(socket, "socket", lambda *a, **k: (_ for _ in ()).throw(AssertionError("network used")))
    page = tmp_path / "i.html"
    assert cli.main(["demo", "--out", str(page)]) == 0
    text = page.read_text()
    assert "{{" not in text and not re.search(r"https?://|src=|@import", text)


def test_commands(tmp_path, capsys):
    log, gate = tmp_path / "log.jsonl", tmp_path / "gate.json"
    log.write_text("\n".join(map(json.dumps, made_up())))
    assert cli.main(["place", str(log), "--reviews", "0.2", "--save", str(gate)]) == 0
    assert "rebook" in capsys.readouterr().out
    assert cli.main(["ask", str(gate), "--action", "rebook", "--amount", "990"]) == 3
    assert cli.main(["ask", str(gate), "--action", "refund", "--amount", "20"]) == 0
    log.write_text('{"action": "x"}')
    assert cli.main(["place", str(log)]) == 2
    assert "has no amount" in capsys.readouterr().err
