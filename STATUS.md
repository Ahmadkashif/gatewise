# Status: done (2026-12-30)

- Tests, from a clean copy: `19 passed in 6.03s`
- Demo: `uv run gatewise demo`, offline, 2.6 s

| Criterion | Evidence |
|---|---|
| 1. One limit per kind | `test_a_kind_that_fails_more_gets_a_lower_limit`, `test_an_action_that_can_be_undone_gets_a_higher_limit` |
| 2. Budget and unknown kinds | `test_the_gate_keeps_to_the_review_budget`, `test_an_unknown_kind_always_goes_to_a_person` |
| 3. Right or wrong by replay | 1,464 of 1,466 stored state checks agree, `test_labels_match_the_benchmarks_own_check` |
| 4. Held-out comparison | `test_no_task_is_both_learned_from_and_judged`, `test_reported_results`, README table |
| 5. Offline demo | `test_demo_offline`, looked at in Chrome at 1200, 390 and 320 px |
| 6. Assumptions shown | `--undo`, README limits |

## Known gaps

- Clearly ahead of one well-placed dollar limit only at a 10% review budget, and that depends on how much undoing is worth.
- Stops harm in dollars, not more mistakes than random checks at a 20% budget.
- Reviewers are assumed to be perfect.
