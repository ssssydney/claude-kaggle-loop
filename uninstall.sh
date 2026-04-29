#!/usr/bin/env bash
# uninstall.sh — remove claude-kaggle-loop from ~/.claude/
set -euo pipefail

CLAUDE_HOME="${CLAUDE_HOME:-$HOME/.claude}"
PLUGIN_NAME="claude-kaggle-loop"
PLUGIN_DIR="$CLAUDE_HOME/plugins/$PLUGIN_NAME"

remove_link() {
    local target="$1"
    if [ -L "$target" ]; then
        rm "$target"
        echo "  removed: $target"
    fi
}

if [ -d "$PLUGIN_DIR" ]; then
    # remove symlinks first
    for skill in "$PLUGIN_DIR/skills"/*/; do
        remove_link "$CLAUDE_HOME/skills/$(basename "$skill")"
    done
    for cmd in "$PLUGIN_DIR/commands"/*.md; do
        remove_link "$CLAUDE_HOME/commands/$(basename "$cmd")"
    done
    rm -rf "$PLUGIN_DIR"
    echo "Plugin uninstalled."
else
    echo "Plugin not found at $PLUGIN_DIR — nothing to do."
fi

echo ""
echo "Note: per-project state (state/ directories, .claude/kaggle-loop.enabled markers)"
echo "is NOT touched. Remove those manually from each Kaggle repo if desired."
