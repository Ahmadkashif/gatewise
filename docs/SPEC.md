# gatewise: specification

**User.** The person who decides which actions of an AI agent need human approval.

**Core idea.** Learn from the agent's past actions how often each kind goes wrong, combine that with the money at stake, and turn it into one dollar limit per kind of action that fits the number of reviews a person can do.

## Criteria

1. From a log of past actions and a review budget, it gives one limit per kind of action. Kinds that go wrong more get lower limits, and actions that can be undone get higher ones.
2. The gate keeps to the review budget on the log it learned from. A kind of action with no record always goes to a person.
3. Recorded actions are marked right or wrong by replay, and the replay is checked against the benchmark's own result.
4. The gate is judged only on tasks it did not learn from, against one dollar limit, whole kinds of action, a more detailed risk score and random checks. Ranges are given for the differences.
5. The demo works offline and shows reviews needed against harm stopped at every budget.
6. Assumptions about harm are visible and can be changed, and their effect is reported.

## Out of scope

Blocking live actions, measuring how well reviewers check, judging actions the agent failed to take, and learning during use.
