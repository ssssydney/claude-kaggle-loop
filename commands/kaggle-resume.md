---
description: Resume a paused loop from its last state
allowed-tools: Read, Bash
---

# /kaggle-resume

Restart `runtime/loop.py` from the saved state.

## Steps

1. Confirm `state/loop_state.json` exists. If not, tell the user "no saved state — use /kaggle-start instead" and exit.
2. Confirm `state/loop.pid` does NOT exist or is stale. If a live PID is found, tell the user the loop is already running and exit.
3. Remove `state/paused.flag` if present.
4. Confirm `ANTHROPIC_API_KEY` is set.
5. Print the saved state for confirmation:
   ```
   Resuming from:
     iter:           N
     best metric:    X.XXXXX (iter M)
     cost so far:    $Y.YY
     no-improvement: K iters
   ```
6. Spawn the same way `/kaggle-start` does:
   ```bash
   nohup python3 <plugin-root>/runtime/loop.py >> state/loop.log 2>&1 &
   echo $! > state/loop.pid
   disown
   ```
7. Verify the process is alive after 2 seconds.
8. Print:
   ```
   ✓ Loop resumed (PID <pid>)
   ```

## What this does NOT do

- Reset any counters
- Forget previous LEARNINGS.md
- Re-run the baseline (state is preserved exactly)
