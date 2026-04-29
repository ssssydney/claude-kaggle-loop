---
description: Start the autoresearch loop as a background process
allowed-tools: Read, Bash, Edit
---

# /kaggle-start

Spawn `runtime/loop.py` as a background process. The loop iterates train.py on its own and writes to `state/`.

## Pre-flight checks

1. Confirm `CLAUDE.md`, `COMPETITION.md`, `GOAL.md`, `verify.sh`, `train.py` exist and are non-empty.
2. Confirm `verify.sh` is executable (`-x`).
3. Confirm `.claude/kaggle-loop.enabled` exists.
4. Confirm `ANTHROPIC_API_KEY` is set in the environment. If not, abort and tell the user.
   - Reminder: never use a subscription session for headless runs — that risks an account ban.
5. Confirm no existing loop is running:
   - If `state/loop.pid` exists and `kill -0 <pid>` succeeds, abort and tell the user to `/kaggle-pause` first.
6. Run `bash verify.sh` once. If it doesn't emit a `METRIC` line, abort and tell the user to fix verify.sh.
7. If `state/attempts.jsonl` already exists with iters > 0, ask the user: "Existing loop has N iters. Resume (continue from current best) or start over (reset state)?"

## Launch

1. If start-over: archive `state/` to `state.bak.<timestamp>/` and recreate empty.
2. Initialize `state/iter.txt` with `0` and `state/LEARNINGS.md` with the empty template (preserve any seed knowledge already there).
3. Append iter 0 to `state/attempts.jsonl` from the baseline verify.sh run.
4. Resolve plugin root → find `runtime/loop.py`. Default: `~/.claude/plugins/claude-kaggle-loop/runtime/loop.py`.
5. Spawn:
   ```bash
   cd "$(pwd)"
   nohup python3 <plugin-root>/runtime/loop.py >> state/loop.log 2>&1 &
   echo $! > state/loop.pid
   disown
   ```
6. Wait 2 seconds, then verify the process is alive: `kill -0 $(cat state/loop.pid)`.
7. Print:
   ```
   ✓ Loop started (PID $(cat state/loop.pid))
   - logs:   state/loop.log
   - state:  state/loop_state.json
   - tail:   tail -f state/loop.log
   - status: /kaggle-status
   - pause:  /kaggle-pause
   ```

## What this command does NOT do

- Submit anything to Kaggle (`/kaggle-submit` is separate)
- Modify train.py or any file other than `state/`
- Block on the loop — control returns to the user immediately
