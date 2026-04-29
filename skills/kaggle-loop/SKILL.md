---
name: kaggle-loop
description: Single-file bootstrap. Use when the user wants to start a Kaggle autoresearch loop — given a Kaggle competition URL (or just intent like "run kaggle on https://...", "start a loop on this comp", "/kaggle-loop"). This skill is self-contained: it installs the rest of the claude-kaggle-loop plugin from GitHub on first use, then orchestrates init → data download → seed knowledge capture → background loop. Works even if the plugin isn't installed yet — that's why this skill exists.
---

# Kaggle Loop — Bootstrap

This is the **only file** the user needs to install manually. Everything else (skills, commands, hooks, runtime, templates) is fetched from GitHub on first invocation.

## Trigger conditions

Run this skill when:
- The user types `/kaggle-loop` (with or without a URL argument)
- The user pastes a Kaggle competition URL with intent to start working on it
- The user says something like "run claude on this kaggle comp", "start a loop on https://kaggle.com/competitions/...", "let's autoresearch this competition"

## Workflow

You will run two phases in order. Phase A only happens once per machine; Phase B runs every invocation.

---

## Phase A — Ensure plugin is installed (idempotent)

Repository: `https://github.com/ssssydney/claude-kaggle-loop`
Install destination: `$HOME/.claude/plugins/claude-kaggle-loop`

### Steps

1. Check if the plugin is already installed:
   ```bash
   PLUGIN_DIR="$HOME/.claude/plugins/claude-kaggle-loop"
   [ -f "$PLUGIN_DIR/runtime/loop.py" ] && [ -f "$PLUGIN_DIR/install.sh" ]
   ```
   If both files exist → skip to Phase B.

2. If missing, ensure required tools are present:
   ```bash
   command -v git >/dev/null || { echo "git not installed; ask user to install git"; exit 1; }
   command -v python3 >/dev/null || { echo "python3 not installed; ask user to install Python 3.10+"; exit 1; }
   ```
   If anything missing, **stop and tell the user** which tool to install. Do not attempt to install system tools yourself.

3. Clone the repository (or pull if a partial clone exists):
   ```bash
   if [ -d "$PLUGIN_DIR/.git" ]; then
       git -C "$PLUGIN_DIR" fetch --quiet origin
       git -C "$PLUGIN_DIR" reset --hard origin/main --quiet
   else
       rm -rf "$PLUGIN_DIR"
       git clone --quiet --depth 1 https://github.com/ssssydney/claude-kaggle-loop.git "$PLUGIN_DIR"
   fi
   ```

4. Run the bundled install script. It handles symlinking skills/commands into `~/.claude/skills/` and `~/.claude/commands/`, plus pip-installing `claude-agent-sdk`:
   ```bash
   bash "$PLUGIN_DIR/install.sh"
   ```

5. Verify install:
   - `~/.claude/skills/kaggle-autoloop/SKILL.md` exists (symlink from plugin)
   - `~/.claude/commands/kaggle-autoloop.md` exists (symlink)
   - `python3 -c "import claude_agent_sdk"` succeeds

   If any check fails, surface the error verbatim and stop. Do not proceed silently.

6. Tell the user (one-liner):
   > "Plugin installed at `~/.claude/plugins/claude-kaggle-loop`. Continuing with the loop setup..."

---

## Phase B — Run the loop (one-shot)

Once the plugin is installed, the **`kaggle-autoloop` skill** at `~/.claude/skills/kaggle-autoloop/SKILL.md` is the source of truth for the rest of the flow. Read it and follow its phases.

If for some reason that skill file is not loadable in this session, replicate its phases manually:

### B.1. Validate inputs

- Extract competition slug from the URL (`https://www.kaggle.com/competitions/<slug>` or `/c/<slug>`).
- Confirm `~/.kaggle/kaggle.json` exists. If not, **stop** — tell the user to set it up at https://www.kaggle.com/settings.
- Confirm `ANTHROPIC_API_KEY` is set. If not, **stop** — and remind the user that subscription credentials are NOT supported for headless runs.
- Confirm the working directory is empty OR is an already-initialized loop project (in which case offer to resume).

### B.2. Initialize project (delegates to `/kaggle-init`)

Run the `/kaggle-init` command flow. Result: `CLAUDE.md`, `COMPETITION.md`, `GOAL.md`, `verify.sh`, `train.py`, `state/`, `.claude/` are populated, plus a first git commit.

### B.3. Auto-fill metadata

```bash
kaggle competitions list -s "<slug>" --csv > /tmp/_meta.csv
kaggle competitions files -c <slug>
kaggle competitions download -c <slug> -p data/
unzip -o data/*.zip -d data/ && rm -f data/*.zip
```

Fill `COMPETITION.md` from kaggle CLI output (name, deadline, type detected from data shape).
Copy first 3 lines of `data/sample_submission.csv` into `COMPETITION.md`'s "Submission format" block.

### B.4. Capture seed knowledge — ASK USER ONCE

> "Any initial experience or domain knowledge you want me to seed the loop with? E.g. 'this comp has known time leakage in the public LB', 'target encoding works well here', 'avoid neural nets — runtime is the bottleneck'. Reply 'none' to skip."

If user gives input, write to `state/LEARNINGS.md` under a `## Seed knowledge (user-provided, iter 0)` heading. The loop will respect these from iter 1.

### B.5. Customize verify.sh CV strategy

Detect from the data:
- Has timestamp column → `TimeSeriesSplit`
- Has a group column (user_id, etc.) → `GroupKFold` (ask user to confirm group column)
- Imbalanced binary classification → `StratifiedKFold`
- Else → `KFold(5)`

Edit verify.sh / cv.py if the default doesn't match.

### B.6. Adapt train.py to actual data

The `train.py.tmpl` ships with placeholder column names (`target`, `id`). Inspect `data/train.csv` and `data/sample_submission.csv` to find the real names; edit train.py accordingly. This is one-time work; the loop won't redo it.

### B.7. Run baseline

```bash
bash verify.sh
```

If success and `METRIC cv=...` line exists → that's iter 0. Append to `state/attempts.jsonl`.
If failure → surface error to user, do NOT start the loop.

### B.8. Start the loop

Run `/kaggle-start`, which spawns `runtime/loop.py` as a background process with the PID written to `state/loop.pid`.

### B.9. Final user message

```
✓ Plugin installed at ~/.claude/plugins/claude-kaggle-loop
✓ Project initialized at <pwd>
✓ Data downloaded (<N> files)
✓ Baseline iter 0: cv=<float>
✓ Loop running (PID <pid>)

Use /kaggle-status to check progress.
Use /kaggle-pause to stop cleanly.
Logs: state/loop.log
```

---

## Hard rules

- DO NOT silently overwrite an existing kaggle project directory. If `CLAUDE.md` and `state/` already exist, ask the user to confirm "resume" vs "abort".
- DO NOT skip the seed-knowledge prompt. It's the user's only chance to inject domain prior. If they say "none", that's fine — but you must ask.
- DO NOT proceed to Phase B if Phase A fails. A half-installed plugin is worse than no plugin.
- DO NOT submit anything to Kaggle (`kaggle competitions submit`) automatically. That's gated behind `/kaggle-submit`.
- DO NOT use the user's Claude.ai subscription credentials for the loop. The loop must run with `ANTHROPIC_API_KEY`.

## Failure modes

| Symptom | Action |
|---|---|
| `git clone` fails (network / 404) | Surface error verbatim; ask user if they have network access |
| `pip install claude-agent-sdk` fails | Tell user to install manually: `pip install --user claude-agent-sdk` |
| `~/.kaggle/kaggle.json` missing | Stop. Point user to https://www.kaggle.com/settings to create token |
| `ANTHROPIC_API_KEY` not set | Stop. Tell user `export ANTHROPIC_API_KEY=sk-ant-...` and try again |
| Working dir already has a different project | Stop. Ask user to choose an empty dir or remove existing files |

## What this skill does NOT do

- It does NOT `sudo` anything. If the system tools are missing, the user installs them.
- It does NOT modify `~/.claude/settings.json` globally. Per-project hooks are wired via the project's own `.claude/settings.json`, written by `/kaggle-init`.
- It does NOT auto-update the plugin on every invocation — only re-clones if missing. To update, the user can manually run `git -C ~/.claude/plugins/claude-kaggle-loop pull && bash ~/.claude/plugins/claude-kaggle-loop/install.sh`.
