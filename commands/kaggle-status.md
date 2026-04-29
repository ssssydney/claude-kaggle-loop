---
description: Render the loop dashboard with metrics, recent iters, and active hypotheses
allowed-tools: Read, Bash
---

# /kaggle-status

Read state files and render a dashboard.

## Inputs

- `state/loop_state.json` — current iter, best metric, cost
- `state/attempts.jsonl` — full iter history
- `state/LEARNINGS.md` — current learnings document
- `state/loop.pid` and `kill -0 <pid>` to detect running vs paused

## Output format

```
=== claude-kaggle-loop status ===
Project:      <COMPETITION.md "Competition: ..." line>
Started:      <state.started_at>
Status:       running (PID 12345) | paused | stopped (reason: <termination_reason>)

Iteration:    23 / 50
Best metric:  0.85213  (iter 23, primary=cv)
Holdout:      0.84891  (iter 23)
LB:           0.847    (iter 20, last submission)
Cost:         $4.32 / $50.00
Time:         2h 17m
No-improve:   0 iters in a row (cap 8)

Last 10 iterations:
iter status    cv        Δ        approach                              summary
14   keep      0.8412    +0.0021  lightgbm_default_baseline             baseline lgbm 5fold
15   revert    0.8401    —        feature_squared_age                   noisy feature, dropped
16   keep      0.8456    +0.0044  add_target_encoding_in_cv             target encoding 3 high-card cats
17   revert    0.8455    —        increase_num_leaves                   marginal, no significance
18   keep      0.8478    +0.0022  catboost_native_categorical           switch from lgbm to catboost
19   revert    0.8470    —        polynomial_age_height                 holdout dropped → likely leakage
20   keep      0.8492    +0.0014  add_datetime_cyclical                 cyclical month, hour, dayofweek
21   keep      0.8521    +0.0029  lightgbm_dart                         dart boosting, num_leaves=63
22   revert    0.8485    —        polynomial_features_all               cv up, holdout down → leakage
23   keep      0.8521    +0.0000  target_encoding_in_cv_loop            re-tuned encoder smoothing

Recent learnings (last consolidation @ iter 20):
  ✓ What works: target encoding inside CV loop, dart boosting
  ✗ DO NOT RETRY: polynomial features across all numerical cols (3 failures)
  ? Open: catboost native categorical handling vs target encoding (mixed results)

Active hypotheses (from LEARNINGS.md "Open questions"):
  - Stacking with OOF predictions
  - Pseudo-labeling on test set
  - Feature interactions for top-5 importance pairs
```

## Special states to surface

- `approach: stalled` in any of last 5 iters → highlight
- `approach: needs_user_action` in any of last 5 iters → highlight + show summary
- Any consecutive `revert` ≥ 3 → warn "consider reviewing LEARNINGS.md and seeding new hypotheses"
- `no_improvement_streak` ≥ 5 → warn "approaching termination cap"
- LEARNINGS.md size > 10K chars → warn "consolidator should compress soon"
- Cost > 80% of cap → warn

## What this does NOT do

- Modify any state file (read-only)
- Make API calls (no Anthropic / Kaggle calls)
- Start/stop the loop
