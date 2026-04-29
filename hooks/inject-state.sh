#!/usr/bin/env bash
# inject-state.sh — UserPromptSubmit hook
# Injects current loop state into the agent's context before each prompt.
# Runs only inside an active claude-kaggle-loop project.
set -u

# Activate only when the marker exists in the project root
[ -f "$(pwd)/.claude/kaggle-loop.enabled" ] || exit 0
# State files exist only after /kaggle-init has run
[ -d "$(pwd)/state" ] || exit 0

# We deliberately inject only the high-leverage subset:
#  - current iter
#  - "What doesn't work (DO NOT RETRY)" — the strongest anti-injection signal
#  - last 3 attempts — short-term context
# The full LEARNINGS.md is NOT injected; agent reads it on demand via the skill system,
# which avoids prompt bloat as the loop accumulates iters.

ITER="$(cat state/iter.txt 2>/dev/null || echo 0)"

# Extract just the "What doesn't work" block (between that header and the next ##)
DONT_RETRY=""
if [ -f state/LEARNINGS.md ]; then
    DONT_RETRY="$(awk '
        /^## What doesn'\''t work/ {flag=1; next}
        /^## / {flag=0}
        flag {print}
    ' state/LEARNINGS.md | head -40)"
fi

# Last 3 attempts as compact JSON (only the fields the agent cares about)
RECENT=""
if [ -f state/attempts.jsonl ]; then
    if command -v jq >/dev/null 2>&1; then
        RECENT="$(tail -3 state/attempts.jsonl | jq -c '{iter, status, primary: .metric.cv, holdout: .metric.cv_holdout, approach, summary: .summary_one_line}' 2>/dev/null)"
    else
        # jq not available — fallback to raw last 3 lines
        RECENT="$(tail -3 state/attempts.jsonl)"
    fi
fi

# Output the injected block (Claude Code reads stdout from this hook and prepends to context)
cat <<EOF
<auto-injected-loop-context>

## Current iteration
${ITER}

## Critical anti-patterns (DO NOT do these)
${DONT_RETRY:-(no entries yet — LEARNINGS.md will accumulate them as iters fail)}

## Recent 3 attempts
${RECENT:-(no attempts yet)}

</auto-injected-loop-context>
EOF
