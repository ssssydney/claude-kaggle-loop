#!/usr/bin/env bash
# guard-edits.sh — PreToolUse hook
# Blocks dangerous tool calls inside an active claude-kaggle-loop project.
set -u

# Activate only when the marker exists
[ -f "$(pwd)/.claude/kaggle-loop.enabled" ] || exit 0

TOOL_NAME="${1:-}"
TOOL_INPUT="${2:-}"

deny() {
    local reason="$1"
    # Claude Code reads denials from stderr as JSON
    printf '{"deny": true, "reason": %s}\n' "$(printf '%s' "$reason" | python3 -c 'import sys,json; print(json.dumps(sys.stdin.read()))' 2>/dev/null || echo "\"$reason\"")" >&2
    exit 1
}

# Need jq for parsing — without it, fail open with a warning (don't block legitimate work)
if ! command -v jq >/dev/null 2>&1; then
    echo "claude-kaggle-loop guard: jq not found, skipping checks (install with: brew install jq)" >&2
    exit 0
fi

# ----------------------------------------------------------------
# 1. Block edits to protected files
# ----------------------------------------------------------------
if [ "$TOOL_NAME" = "Edit" ] || [ "$TOOL_NAME" = "Write" ] || [ "$TOOL_NAME" = "MultiEdit" ]; then
    FILE_PATH="$(printf '%s' "$TOOL_INPUT" | jq -r '.file_path // empty' 2>/dev/null)"
    if [ -n "$FILE_PATH" ]; then
        case "$FILE_PATH" in
            */GOAL.md|*/COMPETITION.md|*/CLAUDE.md)
                deny "Protected file ($FILE_PATH). Loop constitution is owned by the user — surface concerns via the AUTORESEARCH-META summary line, not by editing the rules."
                ;;
            */verify.sh|*/cv.py|*/data_split.py)
                deny "Protected file ($FILE_PATH). The verify pipeline is the source of truth for metric — modifying it would let the loop 'win' by changing the goalposts."
                ;;
            */state/*.jsonl|*/state/LEARNINGS.md|*/state/loop_state.json|*/state/iter.txt)
                deny "Protected file ($FILE_PATH). Loop state is managed by the outer driver, not by per-iteration edits."
                ;;
            */data/test_labels.csv|*/data/holdout.csv|*/data/private*.csv)
                deny "Protected file ($FILE_PATH). Test/holdout labels must not be read during iteration."
                ;;
        esac
    fi
fi

# ----------------------------------------------------------------
# 2. Block dangerous bash commands
# ----------------------------------------------------------------
if [ "$TOOL_NAME" = "Bash" ]; then
    CMD="$(printf '%s' "$TOOL_INPUT" | jq -r '.command // empty' 2>/dev/null)"
    if [ -n "$CMD" ]; then
        # rm -rf is too risky inside an iteration
        if printf '%s' "$CMD" | grep -qE '(^|[[:space:];&|])rm[[:space:]]+-r[fF]?[fF]?[[:space:]]'; then
            deny "Dangerous: rm -rf inside loop iteration. If you really need to delete files, surface to the user."
        fi
        # git operations that rewrite history or push
        if printf '%s' "$CMD" | grep -qE '(^|[[:space:];&|])git[[:space:]]+(push|reset[[:space:]]+--hard|rebase|filter-branch)([[:space:]]|$)'; then
            deny "Dangerous git op blocked. The outer loop owns git state — your iteration is plain edits."
        fi
        # pip --break-system-packages
        if printf '%s' "$CMD" | grep -qE -- '--break-system-packages'; then
            deny "Refusing --break-system-packages. Use a venv or report missing deps via summary line."
        fi
        # Kaggle submission — only via /kaggle-submit
        if printf '%s' "$CMD" | grep -qE 'kaggle[[:space:]]+competitions[[:space:]]+submit'; then
            deny "Kaggle submission must go through /kaggle-submit (consumes daily quota; needs format validation)."
        fi
        # dropping the database / disabling firewall / shutdown — paranoia, but cheap
        if printf '%s' "$CMD" | grep -qiE '(^|[[:space:];&|])(shutdown|halt|poweroff|launchctl[[:space:]]+remove)'; then
            deny "System-level command blocked."
        fi
    fi
fi

# All checks passed
exit 0
