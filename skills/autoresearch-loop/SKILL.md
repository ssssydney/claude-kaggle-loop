---
name: autoresearch-loop
description: Use whenever working inside a Kaggle competition repo with state/loop_state.json or .claude/kaggle-loop.enabled present. Triggers on tasks involving train.py modification, verify.sh execution, or any iterative model optimization. Read references/iterate-protocol.md first if you haven't already in this session.
---

# Autoresearch Loop Protocol

## When this skill is active

You're inside a Kaggle competition repo running an autoresearch loop. External infrastructure handles iteration, git checkpointing, and metric verification. Your job is to make ONE focused improvement to train.py per session.

## Mandatory reading order

1. `references/iterate-protocol.md` — what to do each iteration
2. `references/verify-design.md` — how the verification system works (do not try to game it)
3. `references/escape-hatches.md` — when to break the pattern

## Hard constraints

- Modify ONLY `train.py`. All other files are read-only.
- Never modify `verify.sh`, `cv.py`, `data_split.py`, or anything in `state/`.
- Run `bash verify.sh` to test, but do NOT submit to Kaggle (use `/kaggle-submit`).
- One coherent change per iteration — not bundles of unrelated changes.

## Decision flow

1. Read `CLAUDE.md` (auto-loaded).
2. Read injected context (auto-loaded via hook): current iter, anti-patterns, recent 3 attempts.
3. Read `state/LEARNINGS.md` "What works" and "Open questions" sections.
4. Pick ONE change aligned with the most promising open hypothesis.
5. Implement in train.py.
6. Run `bash verify.sh`, check the METRIC line for sanity.
7. If metric obviously broken (NaN, crash, score jump >0.05) → revert your edit yourself before exiting.
8. If metric looks reasonable → exit. The external loop will decide keep/revert.

## Output requirement

End your final edit to train.py with this trailing comment:

```python
# AUTORESEARCH-META
# approach: <slug-style description, no spaces>
# summary: <one line, ≤100 chars, what changed and expected effect>
```

The external loop parses this for `state/attempts.jsonl`. Without it, the iteration is logged as `unstructured`, which is wasted information.

## When to invoke other skills

- Hit an exception or unexpected metric drop → invoke `error-patterns`.
- Touching CV / encoding / leakage-prone features → invoke `tabular-playbook`.
- Need to download data or check the leaderboard → invoke `kaggle-ops`.
