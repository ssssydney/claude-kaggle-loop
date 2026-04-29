---
description: Cleanly stop the running loop
allowed-tools: Read, Bash, Edit
---

# /kaggle-pause

Stop the currently running loop without killing it mid-iteration.

## Steps

1. Read `state/loop.pid`. If missing, tell the user "no loop running" and exit.
2. Check `kill -0 $(cat state/loop.pid)`. If the PID is dead, clean up the stale `state/loop.pid` and `state/paused.flag`, then exit.
3. Touch `state/paused.flag`. The loop checks this flag at the top of each iteration and exits cleanly.
4. Send `SIGTERM` to the PID:
   ```bash
   kill $(cat state/loop.pid)
   ```
5. Wait up to 60 seconds for the process to exit (it may be mid-iter; we want it to finish gracefully).
6. If still alive after 60s, send `SIGKILL` (`kill -9`) and warn the user that any in-flight iteration was interrupted.
7. Remove `state/loop.pid`.
8. Print:
   ```
   ✓ Loop paused.
   Resume with /kaggle-resume.
   Current state: iter=N best=X.XXXXX cost=$Y.YY
   ```
   (Read `state/loop_state.json` for the values.)

## Side effects

- `state/paused.flag` remains until `/kaggle-resume` removes it.
- `state/loop_state.json` is preserved (this is what /kaggle-resume reads).
- `state/attempts.jsonl` is preserved.
- No git operations — the loop's last successful iter is already committed.
