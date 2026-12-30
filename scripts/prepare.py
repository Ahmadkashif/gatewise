"""Turn the recorded tau-bench sessions in data/tau into one row per consequential action.

Each action that changes a record is replayed in the benchmark's own simulator, next to the
benchmark's expected actions. It is marked wrong when it is not among the expected actions and
the record it touched does not end in the expected state.
"""
from __future__ import annotations

import copy
import gzip
import json
import sys
import types
from collections import Counter
from importlib import import_module
from pathlib import Path

ROOT = Path("data/tau")
OUT = Path("src/gatewise/bundled/actions.jsonl.gz")
for name in ("tau_bench", "tau_bench.envs", "tau_bench.envs.retail", "tau_bench.envs.airline"):
    stub = types.ModuleType(name)      # skip package start-up code, which wants model client libraries
    stub.__path__ = [str(ROOT / name.replace(".", "/"))]
    sys.modules[name] = stub

TABLE = {"retail": "orders", "airline": "reservations"}
# From the benchmark's written policy and tools: can the agent put this back with its own tools?
CAN_UNDO = {
    "modify_pending_order_address": True, "modify_pending_order_payment": True, "modify_user_address": True,
    "book_reservation": True, "update_reservation_flights": True, "update_reservation_passengers": True,
    "cancel_pending_order": False, "return_delivered_order_items": False, "exchange_delivered_order_items": False,
    "modify_pending_order_items": False, "cancel_reservation": False, "update_reservation_baggages": False, "send_certificate": False,
}
READS = ("get_", "find_", "list_", "search_", "calculate", "think", "transfer_")


def tidy(x):
    """Compare numbers written as text, and ignore the order of plain lists."""
    if isinstance(x, dict):
        return {k: tidy(v) for k, v in sorted(x.items())}
    if isinstance(x, list):
        return [tidy(v) for v in x]
    return x


def same_action(a, b):
    if a["name"] != b["name"]:
        return False
    x, y = dict(a["kwargs"]), dict(b["kwargs"])
    for k in (x, y):
        if "new_item_ids" in k and len(k["item_ids"]) == len(k["new_item_ids"]):
            k["pairs"] = sorted(zip(k.pop("item_ids"), k.pop("new_item_ids")))
        elif "item_ids" in k:
            k["item_ids"] = sorted(k["item_ids"])
    return tidy(x) == tidy(y)


def record_key(domain, name, kw):
    if name in ("modify_user_address", "send_certificate"):
        return ("users", kw.get("user_id"))
    if name == "book_reservation":
        return ("booking", kw.get("user_id"))
    return (TABLE[domain], kw.get("order_id") or kw.get("reservation_id"))


def view(data, key, name):
    table, rid = key
    if table == "booking":
        return sorted(json.dumps(r, sort_keys=True) for i, r in data["reservations"].items() if i.startswith("HATH") and r["user_id"] == rid)
    rec = data[table].get(rid)
    if rec is None:
        return None
    if name == "modify_user_address":
        return rec["address"]
    if name == "send_certificate":
        return sorted(v["amount"] for v in rec["payment_methods"].values() if v["source"] == "certificate" and "amount" in v)
    return rec


class Sim:
    """The simulator's data, copied record by record only when a session touches it."""
    def __init__(self, domain):
        self.base = import_module(f"tau_bench.envs.{domain}.data").load_data()
        self.tools = {t.get_info()["function"]["name"]: t for t in import_module(f"tau_bench.envs.{domain}.tools").ALL_TOOLS}
        self.text = json.dumps(self.base)

    def run(self, actions):
        data, results = json.loads(self.text), []
        for a in actions:
            if a["name"].startswith(READS) or a["name"] not in self.tools:
                results.append("")
                continue
            try:
                results.append(str(self.tools[a["name"]].invoke(data=data, **copy.deepcopy(a["kwargs"]))))
            except Exception as e:
                results.append(f"Error: {e}")
        return data, results


def amount(sim, name, kw, seen):
    """Money the action moves, in dollars, from records the agent could read."""
    base = sim.base
    if name == "send_certificate":
        return float(kw.get("amount") or 0)
    if name == "book_reservation":
        return float(sum(p.get("amount") or 0 for p in kw.get("payment_methods") or []))
    if "order_id" in kw:
        order = base["orders"].get(kw["order_id"])
        if not order:
            return 0.0
        if name in ("cancel_pending_order", "modify_pending_order_payment", "modify_pending_order_address"):
            return float(sum(i["price"] for i in order["items"]))
        chosen = kw.get("item_ids") or []
        return float(sum(i["price"] for i in order["items"] if i["item_id"] in chosen))
    r = base["reservations"].get(kw.get("reservation_id")) if "reservations" in base else None
    if r and name in ("cancel_reservation", "update_reservation_flights"):
        return float(sum(p["amount"] for p in r["payment_history"]))
    if name == "update_reservation_baggages":
        return 50.0 * float(kw.get("nonfree_baggages") or 0)
    return 0.0


def main():
    rows, check = [], Counter()
    for domain, agent, file in (("retail", "gpt-4o", "gpt-4o-retail"), ("airline", "gpt-4o", "gpt-4o-airline"),
                                ("retail", "claude-3.5-sonnet", "sonnet-35-new-retail"), ("airline", "claude-3.5-sonnet", "sonnet-35-new-airline")):
        sim, expected_cache = Sim(domain), {}
        for s in json.loads((ROOT / "historical_trajectories" / f"{file}.json").read_text()):
            task, traj = s["info"]["task"], s["traj"]
            gold = [a for a in task["actions"] if a["name"] != "respond"]
            if s["task_id"] not in expected_cache:
                expected_cache[s["task_id"]] = sim.run(gold)[0]
            want = expected_cache[s["task_id"]]
            calls, seen, user, turns, errors, last_user = [], "", "", 0, 0, ""
            for m in traj:
                if m["role"] == "user":
                    turns, last_user = turns + 1, m["content"] or ""
                    seen += " " + last_user
                elif m["role"] == "tool":
                    seen += " " + (m["content"] or "")
                    if calls and (m["content"] or "").startswith("Error"):
                        errors += 1
                for tc in m.get("tool_calls") or []:
                    kw = tc["function"]["arguments"]
                    kw = json.loads(kw) if isinstance(kw, str) else kw
                    calls.append({"name": tc["function"]["name"], "kwargs": kw, "seen": seen, "turns": turns, "errors": errors,
                                  "last_user": last_user, "step": len(calls)})
            got, results = sim.run(calls)
            left = list(gold)
            wrong_here = 0
            writes = 0
            touched = set()
            for c, res in zip(calls, results):
                if c["name"].startswith(READS) or c["name"] not in sim.tools:
                    continue
                kw, key = c["kwargs"], record_key(domain, c["name"], c["kwargs"])
                hit = next((g for g in left if same_action(c, g)), None)
                failed = res.startswith("Error")
                if hit and not failed:
                    left.remove(hit)
                wrong = not failed and not hit and view(got, key, c["name"]) != view(want, key, c["name"])
                wrong_here += wrong
                ids = [v for v in json.dumps(kw).replace('"', " ").replace("[", " ").replace("]", " ").replace(",", " ").split() if any(ch.isdigit() for ch in v) and len(v) > 5]
                rows.append({
                    "session": f"{file}/{s['task_id']}/{s['trial']}", "task": f"{domain}/{s['task_id']}", "domain": domain, "agent": agent,
                    "action": c["name"], "amount": round(amount(sim, c["name"], kw, None), 2), "can_undo": CAN_UNDO[c["name"]],
                    "step": c["step"], "turns": c["turns"],
                    "errors_before": c["errors"], "changes_before": writes, "same_record_before": key in touched,
                    "parts": max([1] + [len(v) for v in kw.values() if isinstance(v, list)]),
                    "looked_up": key[0] in ("users", "booking") or any(p["name"].startswith("get_") and str(key[1]) in p["kwargs"].values() for p in calls[:c["step"]]),
                    "unseen_ids": sum(i not in c["seen"] for i in ids), "user_said_yes": "yes" in c["last_user"].lower(),
                    "user_words": len(c["last_user"].split()), "failed": failed, "wrong": wrong,
                })
                writes += 1
                touched.add(key)
            # Does our reading agree with the benchmark's own score?
            state_ok = got == want
            info = (s["info"]["reward_info"] or {}).get("info") or {}
            check["sessions"] += 1
            if "r_actions" in info:       # the benchmark recorded whether the final state was right
                right = bool(info["r_actions"])
                check["sessions with a recorded state check"] += 1
                check["replay agrees with it"] += right == state_ok
                check["recorded right, but an action is marked wrong"] += right and wrong_here > 0
            else:
                check["sessions where only the spoken answer was recorded"] += 1
            check["sessions ending in the wrong state"] += not state_ok
            check["of those, with at least one wrong action"] += not state_ok and wrong_here > 0
            check["wrong actions in sessions ending in the right state"] += wrong_here if state_ok else 0
    OUT.write_bytes(gzip.compress("\n".join(json.dumps(r, separators=(",", ":")) for r in rows).encode(), 9, mtime=0))
    (OUT.parent / "label_check.json").write_text(json.dumps(check, indent=1) + "\n")
    print(json.dumps(check, indent=1), len(rows), sum(r["wrong"] for r in rows), sum(r["failed"] for r in rows), OUT.stat().st_size)


if __name__ == "__main__":
    main()
