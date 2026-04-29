# Submission Validation

## Pre-submission checklist (the `/kaggle-submit` command runs this)

1. `submission.csv` exists in repo root (produced by `train.py`).
2. Header row matches `sample_submission.csv` exactly (column names, order, case).
3. Row count matches `sample_submission.csv` (typically same `id` column values).
4. No NaN, no empty cells, no infinities.
5. Predicted values are within expected range (probabilities ∈ [0,1] for classification, no negative for non-negative targets, etc.).
6. File size is reasonable (some comps have a max).
7. Last `git log` shows a corresponding `iter N keep` commit so the submission is reproducible.

## Format validation snippet

```python
import pandas as pd
sub = pd.read_csv("submission.csv")
sample = pd.read_csv("data/sample_submission.csv")

assert list(sub.columns) == list(sample.columns), f"column mismatch: {sub.columns.tolist()} vs {sample.columns.tolist()}"
assert len(sub) == len(sample), f"row count {len(sub)} ≠ expected {len(sample)}"
assert sub.iloc[:, 0].equals(sample.iloc[:, 0]), "id column doesn't match expected ids"
assert not sub.isna().any().any(), "found NaN"
print(f"✓ submission.csv looks valid ({len(sub)} rows)")
```

If you're inside an iteration and want to be defensive, run this validation as part of `verify.sh` — it's already designed for guard checks.

## Daily limits

- Typical comp: 5 submissions / 24h (UTC reset).
- Do `kaggle competitions submissions -c <slug>` to see how many you've used today.
- If you're at the limit, `/kaggle-submit` should refuse rather than throw a 429.

## Public vs private LB

- Test set is split. The public LB shows score on a public slice (typically 30%); the final ranking uses the private slice.
- A high public LB does NOT mean a high private LB. Don't optimize against public LB — that's the path to "shake".
- Trust your CV (especially when CV ≈ public LB), and when those agree, trust the model.

## Submission message convention

Make the `-m` argument actually informative — your future self reading 50 submissions deep needs it:

```
iter 23 cv=0.8521 target_encoding_in_cv_loop
iter 25 cv=0.8540 lightgbm_dart + target_encoding
iter 30 cv=0.8551 + datetime_cyclical
```

Format: `iter <N> cv=<float> <approach-slug>`.
