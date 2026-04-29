---
description: Initialize current directory as a Kaggle autoresearch loop project
allowed-tools: Read, Write, Edit, Bash
---

# /kaggle-init

Set up the current directory for autoresearch on a Kaggle competition.

## Steps

1. Verify current directory is a git repo. If not, run `git init` and `git config user.email` / `user.name` if needed.
2. Refuse if any of these already exist (do not overwrite):
   - `CLAUDE.md`, `COMPETITION.md`, `GOAL.md`, `verify.sh`
   - If they exist, tell the user to either rename them or run `/kaggle-resume` instead.
3. Resolve the plugin install root:
   - `~/.claude/plugins/claude-kaggle-loop/` (default)
   - Or wherever `~/.claude/skills/kaggle-autoloop/SKILL.md` symlinks point to
4. Copy templates from `<plugin-root>/templates/`:
   - `CLAUDE.md.tmpl` → `./CLAUDE.md`
   - `COMPETITION.md.tmpl` → `./COMPETITION.md`
   - `GOAL.md.tmpl` → `./GOAL.md`
   - `verify.sh.tmpl` → `./verify.sh` (`chmod +x`)
   - `train.py.tmpl` → `./train.py` (only if no `train.py` exists)
   - `settings.json.tmpl` → `./.claude/settings.json` (rewrite the hook paths to absolute)
5. Create directories: `state/` and `.claude/`
6. Touch `./.claude/kaggle-loop.enabled` (this is the marker hooks check before activating)
7. Append to `.gitignore`:
   ```
   state/raw/
   state/loop.log
   state/loop.pid
   data/
   submission.csv
   .env
   ```
8. Initial commit: `git add -A && git commit -m "Initialize claude-kaggle-loop"`
9. Print next steps to the user:
   - Fill in `COMPETITION.md` (rules, metric, deadline)
   - Fill in `GOAL.md` (target metric, verify command)
   - Customize `verify.sh` for your CV setup if defaults don't fit
   - Adjust `train.py` to read your actual data files
   - Run `/kaggle-start` when ready, OR run `/kaggle-autoloop <url>` from scratch.

## What this command does NOT do

- Download competition data (that's `/kaggle-autoloop`'s job, or the user does it manually with `kaggle competitions download`)
- Fill in COMPETITION.md content beyond the template scaffold (user fills in, or `/kaggle-autoloop` does)
- Start the loop (use `/kaggle-start`)
- Modify ANTHROPIC_API_KEY or any environment variable

## Hook registration

The `.claude/settings.json` written by this command registers two hooks:

- `UserPromptSubmit` → `<plugin-root>/hooks/inject-state.sh`
- `PreToolUse` → `<plugin-root>/hooks/guard-edits.sh`

Both hooks check for `./.claude/kaggle-loop.enabled` before doing anything, so they stay quiet outside this project.
