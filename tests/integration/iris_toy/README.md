# Iris Toy Smoke Test

A minimal "competition" for end-to-end smoke testing the loop without burning API credit on a real Kaggle comp.

## What it tests

- The loop spawns Claude sessions, parses `METRIC` lines, and decides keep/revert.
- The hooks load and don't break.
- LEARNINGS.md gets populated by the consolidator.
- The end-to-end flow `/kaggle-init` → `/kaggle-start` → `/kaggle-status` works.

## What it does NOT test

- Real Kaggle API integration (no `kaggle competitions ...` calls)
- Vision / NLP playbooks
- Long-tail edge cases in `decide_keep_or_revert`

## Running

```bash
cd tests/integration/iris_toy
bash run_smoke.sh
```

The smoke test:
1. Sets up a fake "competition" using sklearn iris
2. Initializes the project
3. Runs 5 loop iterations
4. Asserts the best CV score improved over baseline

Expected runtime: ~10 minutes (most of the time is the agent thinking).
Cost: ~$0.10 with default Sonnet.
