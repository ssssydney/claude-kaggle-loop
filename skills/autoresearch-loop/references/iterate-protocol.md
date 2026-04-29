# Iteration Protocol

## The shape of one iteration

```
[outer loop]   git commit pre        ────────┐
                    ↓                        │
[your session] read CLAUDE.md + LEARNINGS    │
                    ↓                        │
               pick ONE hypothesis           │ scope
                    ↓                        │
               edit train.py                 │
                    ↓                        │
               bash verify.sh                │
                    ↓                        │
               sanity check the METRIC line  │
                    ↓                        │
               write AUTORESEARCH-META       │
                    ↓                        │
               exit                          │
                    ↓                        │
[outer loop]   parse metric, decide keep/revert
               git tag iter-NNNN if keep
               append attempts.jsonl
```

## What "ONE focused change" means

Examples of "one change":
- Add target encoding to 3 categorical features (one technique, applied where it fits)
- Switch from KFold to StratifiedKFold (one CV change)
- Add lag features for the time-series target (one feature family)
- Replace LightGBM with CatBoost (one model swap)
- Tune `num_leaves` and `min_data_in_leaf` together (one hyperparameter family)

NOT "one change":
- Add target encoding AND swap to CatBoost AND tune learning_rate (three things — pick one)
- Refactor the data loading code "while I'm here" (out of scope)
- Add 17 new features at once (you won't be able to attribute the win/loss)

## Picking the ONE change

Read in this order:
1. `state/LEARNINGS.md` "Open questions / untried directions" — these are pre-screened high-value ideas
2. `state/LEARNINGS.md` "What works" — for hints on which families are productive in this comp
3. The auto-injected "Recent 3 attempts" — what was just tried, so you don't repeat
4. The auto-injected "Critical anti-patterns" — DO NOT RETRY entries

If LEARNINGS has open questions, prefer those. Otherwise generate one new hypothesis based on the gap between best CV and theoretical ceiling for this metric.

## Sanity-checking your own change before exiting

Before you write the AUTORESEARCH-META block and exit, ask yourself:
1. Did `bash verify.sh` exit 0?
2. Does the printed `METRIC cv=...` line exist? Is it a real number (not NaN/inf)?
3. Did the score jump >0.05 in either direction? If so → likely a bug; revert before exiting.
4. Did `METRIC guard_pass=1.0` appear?

If any answer is "no", revert your edit (`git checkout -- train.py`) and exit. The outer loop will log it as `no_op` and move on. Do not try to debug — that wastes the session budget.

## The AUTORESEARCH-META block

The outer loop greps for this exact format. Two lines, both starting with `#`:

```python
# AUTORESEARCH-META
# approach: target_encoding_high_cardinality_in_cv_loop
# summary: Target-encode 3 high-card cats inside fold loop. Expect +0.005 CV with no leakage.
```

- `approach`: snake_case slug, ≤80 chars. Used as a search key in attempts.jsonl.
- `summary`: prose, ≤100 chars. What you did and why; sufficient for a future iteration to reason about it.

If the same approach has been tried before and failed, the outer loop's hook will inject that into your context — listen to it.
