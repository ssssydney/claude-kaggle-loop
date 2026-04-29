# Feature Engineering for Tabular

## Categorical encoding

| Feature cardinality | First choice | Notes |
|---|---|---|
| ≤ 10 | One-hot | Fast, interpretable, no leakage |
| 10–100 | Ordinal + LightGBM/CatBoost native handling | Tree models split categorically just fine |
| > 100 (high-cardinality) | Target encoding **inside CV loop** | See leakage-traps.md — getting this right is non-trivial |
| Hierarchical (city → country) | Frequency encoding + group aggregates | Hierarchy preserved through aggregation |

**Hard rule**: Target encoding fitted on full training data and applied at inference time = leakage. Always fit per-fold inside the CV loop. Use `category_encoders.TargetEncoder` or `sklearn.preprocessing.TargetEncoder`.

## Numerical transforms

- **Skewed positive features** → `np.log1p(x)` or Box-Cox.
- **Heavy-tailed** → quantile transform (`sklearn.preprocessing.QuantileTransformer` with output `'normal'`).
- **Bounded counts** → leave them; tree models don't need this.
- **Ratios / differences between two related cols** → almost always worth trying (e.g., `price / area`, `signup_date - last_login`).

For tree models (LightGBM/XGBoost/CatBoost), most numerical transforms are **wasted effort** — trees don't care about monotonic transforms. Save these for linear or NN models only.

## Datetime features

Always extract:
- `year`, `month`, `day`, `dayofweek`, `hour`
- Cyclical encoding for `month`, `hour`, `dayofweek`:
  ```python
  df["month_sin"] = np.sin(2*np.pi*df["month"]/12)
  df["month_cos"] = np.cos(2*np.pi*df["month"]/12)
  ```
- `is_weekend`, `is_holiday` (use `holidays` package for the latter)
- For long timespans: `days_since_first_event` for the row's user/group

Don't use raw datetime as a model input — trees can't extract patterns from a Unix timestamp.

## Interaction features

Generate selectively, not exhaustively:
- Domain-driven: pairs that the user/data dictionary suggests are related
- Importance-driven: take top 5 features by gain, multiply/divide pairwise
- Avoid the trap of "polynomial features for all numerical columns" — it explodes feature count and adds noise

## Aggregations (groupby features)

For each categorical column with cardinality 10–1000, create:
- `count`, `mean of target`, `std of target`, `nunique of <other_cat>` per group
- **Critical**: same leakage rules as target encoding — compute these per CV fold, not on full data

## Feature selection

- Don't aggressive select before you have a good model. Tree models tolerate noise features fine.
- After hyperparameter tuning, drop features with importance ≈ 0; this gives a tiny speed win and not much else.
- `boruta` / `mlxtend` selection is rarely worth it for Kaggle — the marginal gain is small.

## Things that almost never help (don't waste iters)

- PCA on already-encoded categoricals
- Standard scaler before LightGBM (no-op)
- Polynomial features over all columns (explodes, mostly noise)
- "Magic feature engineering" copied from kernels without understanding what it represents in the data
