"""Evaluate on held-out tasks, place the gate, and draw the page."""
from __future__ import annotations

import html
import json
import math
from importlib import resources
from pathlib import Path

from .evaluate import WAYS, bundled, completed, evaluate
from .gate import FLOOR, place

NAMES = {
    "exchange_delivered_order_items": "Exchange items", "return_delivered_order_items": "Return items", "modify_pending_order_items": "Swap items in an order",
    "cancel_pending_order": "Cancel an order", "modify_pending_order_address": "Change order address", "modify_user_address": "Change home address",
    "modify_pending_order_payment": "Change payment method", "book_reservation": "Book a trip", "update_reservation_flights": "Change flights",
    "update_reservation_baggages": "Add bags", "cancel_reservation": "Cancel a trip", "send_certificate": "Send a travel voucher",
    "update_reservation_passengers": "Change passengers",
}


def pct(x: float) -> str:
    return f"{x:.0%}"


def run(out: Path) -> str:
    rows = bundled()
    done = completed(rows)
    e = evaluate(rows)
    at = {b: i for i, b in enumerate(e["budgets"])}
    kinds = {}
    for r in done:
        kinds.setdefault(r["action"], {"undo": r["can_undo"], "dots": []})["dots"].append([round(max(r["amount"], FLOOR)), int(r["wrong"])])
    gates = [place(done, b) for b in e["budgets"]]
    order = sorted(kinds, key=lambda k: gates[at[0.2]].limit(k, kinds[k]["undo"]))
    lanes = [{"name": NAMES[k], "undo": kinds[k]["undo"], "dots": kinds[k]["dots"], "wrong": sum(d[1] for d in kinds[k]["dots"]),
              "limits": [None if math.isinf(v := g.limit(k, kinds[k]["undo"])) else round(v) for g in gates]} for k in order]
    data = {"lanes": lanes, "budgets": e["budgets"], "curves": {w: [[round(p["reviews"], 4), round(p["harm"], 4), round(p["wrong"], 4)] for p in c] for w, c in e["curves"].items()}}
    table = ""
    for w, label in WAYS.items():
        cells = "".join(f'<td data-label="{b:.0%} budget">{pct(e["curves"][w][at[b]]["harm"])}</td>' for b in (0.1, 0.2, 0.3, 0.5))
        table += f"<tr{' class=ours' if w == 'gatewise' else ''}><th scope=row>{html.escape(label)}</th>{cells}</tr>"
    g, a = e["curves"]["gatewise"][at[0.2]], e["curves"]["amount"][at[0.2]]
    hundred, gap10, gap20 = e["hundred_dollar_limit"], e["gaps"]["0.1"]["amount"], e["gaps"]["0.2"]["amount"]
    fill = {"DATA": json.dumps(data, separators=(",", ":")), "TABLE": table, "ACTIONS": f"{e['actions']:,}", "WRONG": e["wrong"], "SESSIONS": f"{e['sessions']:,}",
            "TASKS": e["tasks"], "HUNDRED": pct(hundred["reviews"]), "G20": pct(g["harm"]), "R20": pct(g["reviews"]), "W20": pct(g["wrong"]), "A20": pct(a["harm"]),
            "GAP10": f"{gap10[0] * 100:+.0f} and {gap10[1] * 100:+.0f}", "GAP20": f"{gap20[0] * 100:+.0f} and {gap20[1] * 100:+.0f}"}
    page = resources.files("gatewise.bundled").joinpath("page.html").read_text(encoding="utf-8")
    for k, v in fill.items():
        page = page.replace("{{" + k + "}}", str(v))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    lines = [f"{e['actions']:,} completed actions from {e['sessions']:,} recorded sessions, {e['wrong']} wrong. Judged on tasks the gate did not learn from.",
             "Share of harm stopped, by share of actions a person checks:", f"{'':38}" + "".join(f"{b:>7.0%}" for b in (0.1, 0.2, 0.3, 0.5))]
    lines += [f"  {label:36}" + "".join(f"{e['curves'][w][at[b]]['harm']:>7.0%}" for b in (0.1, 0.2, 0.3, 0.5)) for w, label in WAYS.items()]
    lines += [f"A $100 limit for everything would send {hundred['reviews']:.0%} of actions to a person.", f"Wrote {out}"]
    return "\n".join(lines)
