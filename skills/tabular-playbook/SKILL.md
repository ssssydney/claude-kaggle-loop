---
name: tabular-playbook
description: Use when the Kaggle competition involves tabular data (CSV inputs, classification/regression targets, row-as-sample structure). Detect by reading COMPETITION.md or inspecting data file shape. Provides feature engineering patterns, CV strategies, and leakage traps.
---

# Tabular Competition Playbook

## When to use

`COMPETITION.md` indicates Tabular classification / regression / time series, OR the data files are CSV/parquet with row-as-sample structure (one row per training example).

If COMPETITION.md says vision or NLP, do NOT load this skill — load a different playbook (or the autoresearch-loop skill alone if no playbook exists).

## Detail references

- `references/feature-engineering.md` — categorical encoding, numerical transforms, interaction features
- `references/cv-strategies.md` — KFold / StratifiedKFold / GroupKFold / TimeSeriesSplit decision tree
- `references/leakage-traps.md` — target encoding, time-based features, group leakage, the duplicate-row trap

## Critical anti-patterns (read before iterating)

- Target encoding fitted **outside** the CV loop → leakage. See leakage-traps.md.
- Datetime features without cyclical encoding → wasted signal. See feature-engineering.md.
- Random KFold on time series → catastrophic. See cv-strategies.md.
- Standard scaler / fillna fit on full data including test → leaks test distribution.
- Feature that uses the target's row index (e.g., `df.index.values` after sorting by target) → leaks target.

## Standard tabular workflow

1. Inspect data shape, missing values, dtypes (one-time, log to a comment in train.py).
2. Establish a clean baseline (LightGBM with default hyperparameters, vanilla CV) — that's the loop's iter 0.
3. Per-iteration, pick from this priority order:
   - **Validation correctness first** — fix CV strategy if it's clearly wrong (TimeSeriesSplit for time series, GroupKFold for grouped data).
   - **Feature engineering** — encoding, interactions, lags, aggregates.
   - **Model variation** — try CatBoost, XGBoost, LightGBM with `dart`.
   - **Hyperparameter tuning** — only after the model architecture is settled.
   - **Ensembling / stacking** — last, when you have ≥3 strong base models.

Each iter touches **one** of those layers. Don't tune hyperparameters of a model whose features still aren't right.
