---
name: error-patterns
description: Use when encountering errors, unexpected metric drops (>0.05 in either direction), or suspicious behavior during iterations. Contains accumulated error patterns from past competitions. Each pattern in patterns/ has its own trigger conditions in YAML frontmatter.
---

# Error Patterns Library

## When to use

- Bash command returned non-zero exit code
- Metric jumped suspiciously (>0.05 in either direction)
- Unexpected exception during train.py execution
- verify.sh produced no `METRIC` lines

## How patterns are organized

The `patterns/` directory contains markdown files, each describing one specific error pattern. Each file has YAML frontmatter with `trigger` (regex or symptom) and `trigger-context` (when this pattern applies).

```
patterns/
├── memory-error-large-dataframe.md
├── nan-loss-during-training.md
├── kaggle-401-auth-error.md
└── ...
```

(In v0.1 of the plugin, this directory ships empty. Patterns are accumulated by `/kaggle-postmortem` after each competition.)

## Decision flow

1. Match the current symptom against `patterns/*.md` frontmatter.
2. If matched, read the full pattern file; apply the documented fix.
3. If no match, document the new pattern in `state/LEARNINGS.md` "What doesn't work" section, with enough detail that `/kaggle-postmortem` can later promote it to a pattern file.

## How to add new patterns

After a competition ends, the user runs `/kaggle-postmortem`. This walks through `state/LEARNINGS.md` "What doesn't work" entries and offers to convert the most reusable ones into pattern files.

A good pattern file:
- Has a precise `trigger` regex/symptom (so future Claude Code can match on it)
- Names the underlying cause (not just the symptom)
- Gives a concrete fix, not vague advice
- Is general enough that it applies across competitions (not "specific to titanic")

A pattern is rejected if:
- It's just a verbatim error message with no diagnosis
- The fix is "try other things until it works"
- The cause is competition-specific (e.g., "this dataset has weird timezone handling") — that belongs in COMPETITION.md, not error-patterns

## Pattern file template

```markdown
---
trigger: "MemoryError|killed by signal 9|out of memory"
trigger-context: when reading or pivoting a large dataframe in train.py
---

# Memory Error on Large DataFrame Operation

## Symptom
Process crashes with MemoryError, OOMKilled, or 'killed by signal 9' during a pandas operation
(typically `merge`, `pivot`, or `pd.concat`).

## Cause
DataFrame in memory exceeds available RAM, often because intermediate columns are float64 and could be float32, or because the operation creates a dense Cartesian product.

## Fix
1. Downcast dtypes:
   ```python
   for c in df.select_dtypes('float64'):
       df[c] = df[c].astype('float32')
   for c in df.select_dtypes('int64'):
       df[c] = pd.to_numeric(df[c], downcast='integer')
   ```
2. Use `polars` or `pyarrow` for the heavy operation, then convert back if needed.
3. Process in chunks: `pd.read_csv(..., chunksize=100_000)`.

## Confirmed across
- `comp-foo` 2025-12, fix #1 worked
- `comp-bar` 2026-02, needed fix #2
```

The `patterns/` directory is intentionally empty in this initial release. Quality > quantity.
