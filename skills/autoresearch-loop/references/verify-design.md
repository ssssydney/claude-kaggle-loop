# Verify Script Design

## What verify.sh does

`verify.sh` is the **source of truth for metric**. The outer loop parses its stdout for lines of this exact format:

```
METRIC <name>=<float>
```

Standard metrics emitted:
- `METRIC cv=<float>` — primary cross-validation score (the optimization target)
- `METRIC cv_holdout=<float>` — score on a held-out split that the loop NEVER sees during iteration
- `METRIC guard_pass=<0.0|1.0>` — sanity tests; if 0.0 the iteration is auto-reverted

## Why holdout exists

The loop optimizes against CV, which means the model can overfit *to the CV procedure itself* (e.g., feature engineering that happens to look good on that specific KFold split). The holdout is a fixed slice the loop never selects on. If CV jumps but holdout doesn't move with it, the outer loop interprets that as **leakage** and auto-reverts.

You should NOT try to "improve" the holdout score directly — that would defeat its purpose. Just don't break it.

## You must not modify verify.sh

Reasons:
1. The hook will block any edit to verify.sh.
2. Even if it didn't, modifying verify.sh would let you "improve the metric" by relaxing the metric definition — that's cheating, not optimization.
3. The outer loop will detect the modification (file checksum or git status) and abort.

If you genuinely think verify.sh is wrong (e.g., wrong CV strategy for the data type), surface that to the user — pause the loop and have them edit verify.sh manually, then resume.

## Reading verify.sh output

When you run `bash verify.sh`, expect output like:

```
[CV] fold 1/5 score=0.8456
[CV] fold 2/5 score=0.8512
...
METRIC cv=0.8521
METRIC cv_holdout=0.8489
METRIC guard_pass=1.0
```

The `METRIC` lines are what matter. Everything else is logging.

## What to do if verify.sh fails

| Symptom | Likely cause | Action |
|---|---|---|
| Non-zero exit | train.py crashed | revert your edit, exit |
| No `METRIC cv=...` line | train.py ran but didn't produce predictions | revert, exit |
| `METRIC cv=nan` | numerical instability in your change | revert, exit |
| `METRIC guard_pass=0.0` | broke an existing test | read test failure, fix or revert |
| Timeout (>15min) | inefficient code or runaway training | revert, exit |

In all failure cases: `git checkout -- train.py` to revert just train.py, then exit.

## Submission scoring (LB)

`verify.sh` does NOT submit to Kaggle. LB scores are populated separately:
- The user runs `/kaggle-submit` manually after a promising CV iter.
- The submission's LB score is appended to `state/attempts.jsonl` as a manual edit by the user or the `/kaggle-submit` command.

Never try to read LB scores from `state/attempts.jsonl` to optimize against them — they're sparse, late, and tempting you to overfit.
