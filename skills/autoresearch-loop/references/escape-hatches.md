# Escape Hatches

When to break the "one focused change per iteration" pattern and surface to the user instead.

## Surface to the user when:

### 1. The optimization is stuck on a fundamental constraint

Symptoms:
- 5+ iters in a row reverted, all due to the same family of failure
- LEARNINGS.md "Open questions" is empty AND no fresh hypothesis comes to mind
- Best CV has plateaued at a level that's far below the public LB top-100

Action:
- Edit train.py with a comment block explaining the diagnosis
- Set `# AUTORESEARCH-META` with `approach: stalled` and a summary describing what's blocking
- Exit; the outer loop's no-improvement-streak counter will trigger termination, the user will see your diagnosis when they read attempts.jsonl

### 2. verify.sh appears miscalibrated

Symptoms:
- CV consistently disagrees with holdout direction
- `guard_pass` flickers between 0 and 1 with no code change to the guard
- Verify takes >15 min and constantly times out

Action:
- Do NOT modify verify.sh (it's protected and would be reverted)
- In your AUTORESEARCH-META summary, write `verify miscalibrated: <one-sentence diagnosis>` and exit
- The user will pause, fix verify.sh, then resume

### 3. The competition needs an external action

Symptoms:
- Need to submit to LB to know if a CV gain is real
- Need to download a new dataset or pre-trained model
- Need GPU time the local machine doesn't have

Action:
- Set `approach: needs_user_action`
- Set `summary: <action requested>` (e.g., `summary: submit current CV-best to LB; need real LB feedback`)
- Exit. The user runs `/kaggle-status` and sees the request.

### 4. You're about to do something the rules forbid

Examples:
- The competition rules say "no external data" but you'd need an external dataset to make progress
- The rules say "single model only" but stacking is the obvious next step
- The submission file has a strict format and you've discovered your output violates it

Action:
- DO NOT do the forbidden thing.
- Edit train.py with `# RULE-CONFLICT: <description>` and exit with a `needs_user_action` summary.

## Things that are NOT escape-hatch worthy

These should be handled inline, not surfaced:

- A single bad iter (just revert, try a different angle next iter)
- Curiosity about a new technique (just try it; the loop will judge)
- "I think we should refactor this" (you can't, it's read-only beyond train.py)
- Wanting to add logging or print statements (just do it inline, the loop ignores stdout chatter)

## How escape hatches surface to the user

The user runs `/kaggle-status` periodically. The dashboard surfaces:
- Iters where `approach = stalled`
- Iters where `approach = needs_user_action`
- The 3 most recent reverts with their `summary` text

So the only way to talk to the user **between** their dashboard checks is via the `summary` line. Use it well — be specific about what you need them to do.
