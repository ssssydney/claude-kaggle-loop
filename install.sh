#!/usr/bin/env bash
# install.sh — install claude-kaggle-loop plugin into ~/.claude/
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLAUDE_HOME="${CLAUDE_HOME:-$HOME/.claude}"
PLUGIN_NAME="claude-kaggle-loop"
PLUGIN_DIR="$CLAUDE_HOME/plugins/$PLUGIN_NAME"

bold() { printf "\033[1m%s\033[0m\n" "$1"; }
ok()   { printf "\033[32m✓\033[0m %s\n" "$1"; }
warn() { printf "\033[33m!\033[0m %s\n" "$1"; }
err()  { printf "\033[31m✗\033[0m %s\n" "$1" >&2; }

bold "Installing $PLUGIN_NAME → $PLUGIN_DIR"

# 1. preflight: check Claude Code, python, git
if ! command -v claude >/dev/null 2>&1; then
    err "Claude Code CLI 'claude' not found in PATH. Install Claude Code v2.1.111+ first."
    exit 1
fi
ok "Claude Code present"

if ! command -v python3 >/dev/null 2>&1; then
    err "python3 not found. Need Python 3.10+."
    exit 1
fi
PY_VER="$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
ok "Python $PY_VER"

if ! command -v git >/dev/null 2>&1; then
    err "git not found. Loop relies on git for keep/revert."
    exit 1
fi
ok "git present"

# 2. warn about subscription account
if [ -z "${ANTHROPIC_API_KEY:-}" ]; then
    warn "ANTHROPIC_API_KEY is not set in your environment."
    warn "DO NOT run the loop using subscription/login credentials — that risks an account ban."
    warn "Get an API key at https://console.anthropic.com and export ANTHROPIC_API_KEY before running /kaggle-start."
fi

# 3. install plugin files
mkdir -p "$PLUGIN_DIR"
rsync -a --delete \
    --exclude '.git' \
    --exclude 'tests' \
    --exclude 'install.sh' \
    --exclude 'uninstall.sh' \
    --exclude 'DEVELOPMENT.md' \
    "$SCRIPT_DIR/" "$PLUGIN_DIR/"
chmod +x "$PLUGIN_DIR/hooks/"*.sh 2>/dev/null || true
chmod +x "$PLUGIN_DIR/runtime/loop.py" 2>/dev/null || true
ok "Files copied to $PLUGIN_DIR"

# 4. install Python deps for runtime
if ! python3 -c "import claude_agent_sdk" 2>/dev/null; then
    bold "Installing claude-agent-sdk..."
    python3 -m pip install --user --quiet 'claude-agent-sdk>=0.1.0' || {
        warn "pip install failed — install manually: pip install claude-agent-sdk"
    }
fi
ok "Python deps ready"

# 5. symlink user-level skills/commands so Claude Code discovers them
mkdir -p "$CLAUDE_HOME/skills" "$CLAUDE_HOME/commands"

link_dir() {
    local src="$1" dst="$2"
    [ -e "$src" ] || return 0
    if [ -L "$dst" ] || [ -e "$dst" ]; then
        rm -rf "$dst"
    fi
    ln -s "$src" "$dst"
}

for skill in "$PLUGIN_DIR/skills"/*/; do
    name="$(basename "$skill")"
    link_dir "$skill" "$CLAUDE_HOME/skills/$name"
done
ok "Skills linked into $CLAUDE_HOME/skills/"

for cmd in "$PLUGIN_DIR/commands"/*.md; do
    name="$(basename "$cmd")"
    link_dir "$cmd" "$CLAUDE_HOME/commands/$name"
done
ok "Commands linked into $CLAUDE_HOME/commands/"

bold ""
bold "Installed. Next steps:"
echo "  1. cd into a Kaggle competition working directory"
echo "  2. export ANTHROPIC_API_KEY=sk-ant-..."
echo "  3. claude"
echo "  4. > /kaggle-autoloop  (one-shot init + start)"
echo "     OR step-by-step: /kaggle-init → fill files → /kaggle-start"
