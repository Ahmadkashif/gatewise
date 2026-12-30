# gatewise

Teams that let an AI agent issue refunds or change bookings must choose which actions a person approves first, and the choice is usually a guess. gatewise learns the choice from past actions: it gives each kind of action its own dollar limit, sized to the number of reviews a person can do.

![The gatewise page: each kind of action is a lane with a barrier at its dollar limit](demo/screenshot.png)

## Quick start

```sh
uv run gatewise demo                     # offline, about 3 seconds, writes demo/index.html
uv run gatewise place --reviews 0.2      # the limits for a person who can check 20% of actions
uv run pytest
```

With your own log, one JSON object per line:

```sh
echo '{"action": "refund", "amount": 120, "can_undo": false, "wrong": true}' >> log.jsonl
uv run gatewise place log.jsonl --reviews 0.2 --save gate.json
uv run gatewise ask gate.json --action refund --amount 900    # exit code 3 means ask a person
```

## Results

Measured on 2,402 completed actions from 1,502 recorded tau-bench sessions, where two AI agents served simulated shop and airline customers. 627 actions (26%) were wrong. Every gate was judged on tasks it did not learn from. The table shows the share of harm stopped at four review budgets.

| Where the gate sits | 10% | 20% | 30% | 50% |
|---|---|---|---|---|
| **A limit for each kind of action (gatewise)** | **49%** | **61%** | **77%** | **89%** |
| One dollar limit for everything, set from the same records | 36% | 58% | 73% | 91% |
| Whole kinds of action | 13% | 21% | 50% | 78% |
| Limit per kind, plus session details | 46% | 62% | 75% | 89% |
| Random checks | 12% | 27% | 34% | 54% |

What this says:

- **It clearly beats gating whole kinds of action**, by 40 points at a 20% budget (95% range 12 to 60).
- **It does not clearly beat one well-placed dollar limit.** It is ahead at 10% (95% range +2 to +28 points). At 20% (-4 to +12), 30% and 50% the ranges include no gain.
- **A guessed limit is costly.** A $100 limit would send 86% of actions to a person.
- **More detail did not help.** A logistic regression that also used earlier errors, conversation length and other signs was no better, so the tool uses the simple version.
- **It protects money and does not find more mistakes.** At 20% it stops 61% of the harm but 18% of wrong actions, no more than random checks would.

## How it works

1. For each kind of action, it counts how often it went wrong. Kinds with few records are pulled toward the overall rate.
2. Expected harm is that rate times the money at stake. An action the agent can undo counts for a quarter, and one that moves no money counts as $25.
3. It sets the cut-off so that the chosen share of past actions goes to a person, then writes it as a dollar limit per kind. A kind never seen before always goes to a person.

No language model is used, and the package has no dependencies.

**How actions were marked wrong.** `scripts/prepare.py` replays each session in the benchmark's own simulator. An action is wrong if it is not one of the task's expected actions and the record it touched does not end in the expected state. For 1,466 sessions the benchmark had stored its own check of the final state, and the replay agrees in 1,464.

## Limits

- The quarter for undoing and the $25 are our choices (`--undo` changes the first). The gain over one dollar limit depends on them: at a 20% budget it is 11 points if an undoable action counts for a tenth, 3 points at a quarter, and none at a half or more.
- It assumes the person catches every wrong action they are shown.
- A gate cannot catch what an agent failed to do. In 331 of the 856 sessions that ended in the wrong state, no action was wrong and something was missing.
- 360 actions that the tools refused are left out, because they changed nothing.
- Simulated customers and 2024 agents. The limits here are an example, not advice for a real shop or airline.
- A few expected answers in the benchmark may themselves be wrong.

## Rebuild the data

```sh
git clone --depth 1 https://github.com/sierra-research/tau-bench data/tau
python3 scripts/prepare.py      # about 2 minutes
```

## Licence

Code: [MIT](LICENSE). Data: tau-bench, MIT, see [DATA_LICENSES.md](DATA_LICENSES.md).
