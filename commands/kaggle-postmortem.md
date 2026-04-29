---
description: After a competition ends, distill LEARNINGS.md "DO NOT RETRY" entries into reusable error patterns
allowed-tools: Read, Write, Edit
---

# /kaggle-postmortem

Run after a competition ends. Walks through `state/LEARNINGS.md` "What doesn't work" entries and offers to convert the most reusable ones into pattern files in `~/.claude/skills/error-patterns/patterns/`.

## When to run

- The competition has ended (final LB published)
- The loop has 30+ iterations of evidence
- You want to make this competition's learnings carry over to future ones

## Steps

1. Confirm `state/LEARNINGS.md` exists and has a "What doesn't work (DO NOT RETRY)" section.
2. Parse each bullet under that section. For each entry:
   - Extract the failure description
   - Look up the referenced iters in `state/attempts.jsonl` to get full context (approach, summary, error)
3. For each entry, ask the user:
   ```
   Entry: <text>
   Context: <iter context>
   Promote to ~/.claude/skills/error-patterns/patterns/? (y/N/skip-all)
   ```
4. For each `y`:
   - Generate a pattern filename: `<slug-from-entry>.md` (kebab-case, ≤40 chars)
   - Write a pattern file to `~/.claude/skills/error-patterns/patterns/<filename>` with:
     - YAML frontmatter (`trigger`, `trigger-context`)
     - Symptom / Cause / Fix sections
     - "Confirmed in" line referencing this competition
   - Show the user the generated file and ask for confirmation before saving.
5. Print a summary:
   ```
   Promoted 3 patterns:
     - memory-error-large-dataframe.md
     - target-encoding-leakage.md
     - kfold-on-time-series.md
   Skipped 2 entries (too competition-specific).
   ```

## What makes a good promotion candidate

- Failure was caused by a specific anti-pattern (not a one-off bug)
- The fix is concrete and applies beyond this competition
- The pattern has been confirmed at least once in past competitions OR has a high-confidence root-cause analysis

## What does NOT make a good candidate

- "I tried X and it didn't work" with no diagnosis of why
- Competition-specific data quirks ("this dataset's date column is in CST not UTC")
- Failures of poorly-defined hypotheses ("tried random forest, didn't help")

For these, leave them in this comp's LEARNINGS.md — they don't transfer.

## Output: a pattern file

Example generated file `~/.claude/skills/error-patterns/patterns/target-encoding-leakage.md`:

```markdown
---
trigger: "cv jump >0.02 when adding target.encoder|target_encoding|TargetEncoder"
trigger-context: when introducing target encoding for high-cardinality categoricals in tabular comps
---

# Target Encoding Leakage

## Symptom
CV jumps suspiciously (often >0.02) right after adding target encoding.
Holdout doesn't move with it (or moves opposite). Public LB regresses on submission.

## Cause
TargetEncoder.fit() called on full training data BEFORE the CV loop, so each fold's
validation rows have already "seen" their own target during fit.

## Fix
Fit per-fold inside the CV loop. Use `sklearn.preprocessing.TargetEncoder(cv=5)` (CV-aware fit-transform)
or roll your own per-fold loop with `OneHotEncoder` + `category_encoders.TargetEncoder`.

## Confirmed in
- comp-name (2026-04), iters 15, 22, 28
```

## Side effects

- Pattern files are added to `~/.claude/skills/error-patterns/patterns/` (user-level, persists across competitions)
- This competition's LEARNINGS.md is unchanged
- A short note appended to `state/loop.log`: `postmortem: promoted N patterns`
