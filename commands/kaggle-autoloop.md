---
description: One-shot — given a Kaggle competition URL, init the project, capture seed knowledge, and start the loop
allowed-tools: Read, Edit, Write, Bash, Glob, Grep
---

# /kaggle-autoloop

Bootstrap a Kaggle autoresearch loop end-to-end with minimum input from the user.

## Usage

```
/kaggle-autoloop <competition-url>
```

Or just `/kaggle-autoloop` and the command will ask for the URL.

## Behavior

This command invokes the `kaggle-autoloop` skill, which handles:

1. URL → competition slug
2. Kaggle credentials check
3. Anthropic API key check
4. `/kaggle-init` (templates + git + state dir)
5. Auto-fill `COMPETITION.md` from kaggle CLI metadata
6. Download competition data into `data/`
7. Ask the user (exactly once) for seed knowledge → write to `state/LEARNINGS.md`
8. Customize `verify.sh` based on detected CV strategy
9. Run the baseline once, log iter 0 to `state/attempts.jsonl`
10. `/kaggle-start` (spawns `runtime/loop.py` in the background)

## What the user sees at the end

A short status block:

```
✓ Project initialized at /path/to/comp
✓ Data downloaded to data/ (3 files, 142 MB)
✓ Baseline run: cv=0.72341 (iter 0)
✓ Loop started (PID 12345)

Use /kaggle-status to check progress.
Use /kaggle-pause to stop cleanly.
Logs: state/loop.log
```

If anything fails (missing credentials, ambiguous CV strategy, baseline crash), the command stops and tells the user exactly what to fix — never silently falls through.

## Implementation

Read and follow `skills/kaggle-autoloop/SKILL.md` step by step. That skill is the source of truth for the full sequence.
