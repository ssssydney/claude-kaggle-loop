# CV Strategy Decision Tree

## Pick the right splitter — get this wrong, the loop optimizes garbage

```
Is the data chronological? (timestamp column, sequence matters)
├── Yes → TimeSeriesSplit (gap=N if there's a forecasting horizon)
└── No
    │
    Is there a "group" column where rows in the same group must stay together?
    │ (e.g., user_id, patient_id, transaction_session_id)
    ├── Yes → GroupKFold
    └── No
        │
        Is the target imbalanced? (binary <10% positive, multiclass with rare classes)
        ├── Yes → StratifiedKFold (by target)
        └── No → KFold
```

## Folds count

- 5 folds is the safe default. Faster than 10, less variance than 3.
- 10 folds when:
  - Dataset is small (<10K rows)
  - Single fold variance is very high (you'd be paying for it anyway)
- 3 folds when:
  - Each fold takes >20 min and the loop is too slow
  - You're early in the loop and want fast iteration

## Stratified-Group K-Fold (the underused option)

When you have **both** an imbalanced target **and** group structure:
```python
from sklearn.model_selection import StratifiedGroupKFold
cv = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)
```

This keeps groups together AND balances target per fold. If your data has both properties and you're using plain KFold, fix that immediately.

## Time-series-aware splits

```python
from sklearn.model_selection import TimeSeriesSplit
cv = TimeSeriesSplit(n_splits=5, gap=7)  # gap=7 days between train end and val start
```

`gap` matters when there's a forecasting horizon. If you predict t+7, training on t-1 and validating on t+0 is leakage; you need a 7-day gap.

For competition test sets that span a future window (test = "predict next month"), make your CV mimic that: train on past N months, validate on month N+1, then slide.

## Random state

Pin `random_state=42` (or any fixed value) on the CV splitter. Otherwise iter-to-iter CV variance pollutes the keep/revert signal — you'll mistake noise for improvement.

The data's intrinsic noise is fine; the CV's randomness is not.

## Holdout

`verify.sh` already maintains a held-out split that the loop never sees during iteration. **Do not change which rows are in the holdout** — that's the whole point.

If you discover the holdout was sampled wrong (e.g., it accidentally includes time-future leakage), surface to the user via the escape-hatch protocol; do NOT modify the holdout selection logic yourself.

## Common CV mistakes

| Mistake | Symptom | Fix |
|---|---|---|
| KFold on time series | CV >> LB by huge margin | TimeSeriesSplit |
| GroupKFold's groups not actually grouped | CV fold std is huge | check group column has the structure you expect |
| Stratify on a continuous target (regression) | TypeError or nonsense | use bins of target for stratification, or just KFold |
| Same random_state across changes | Two iters look identical when they shouldn't | this is fine, actually — pinning state is correct |
| Different random_state each iter | Iter-to-iter "improvements" are within noise | pin state |
