# claude-kaggle-loop

> Run Claude Code on a Kaggle competition until you wake up to a better leaderboard score.

A plugin for [Claude Code](https://claude.com/claude-code) that runs a self-iterating "autoresearch loop" on a Kaggle competition: each iteration the agent makes one focused improvement to `train.py`, the verify pipeline scores it, and an outer driver decides keep or revert (with git tagging every kept iteration). Knowledge accumulates across iterations in a structured `LEARNINGS.md`, and across competitions in a per-user error-patterns library.

## What this does

```
1. /kaggle-autoloop https://www.kaggle.com/competitions/<slug>
   → downloads data, fills metadata, asks for seed knowledge,
     starts a background loop
2. Loop runs in the background, iterating train.py 50× over a few hours
3. /kaggle-status shows iter, best CV, cost, recent learnings
4. /kaggle-submit when you have a CV-best worth burning a daily quota on
```

## What this does NOT do

- ❌ Auto-rent GPUs (decision stays with you)
- ❌ Auto-submit (every submission requires `/kaggle-submit` confirmation)
- ❌ Work with Claude subscription/login accounts (API key required — using a subscription session for headless runs risks an account ban)
- ❌ Modify your `verify.sh`, `COMPETITION.md`, or anything outside `train.py` from inside the loop (hooks block it)

## Requirements

- Anthropic API key (NOT a subscription session) — get one at https://console.anthropic.com
- Claude Code v2.1.111+
- Python 3.10+
- `~/.kaggle/kaggle.json` configured (https://www.kaggle.com/settings → "Create New API Token")
- Git
- `jq` recommended (for richer hook context)

## Quick start (one-line install)

You install **one file**. Claude Code does the rest — it clones the repo, runs the install script, and starts the loop.

```bash
mkdir -p ~/.claude/skills/kaggle-loop && \
  curl -fsSL https://raw.githubusercontent.com/ssssydney/claude-kaggle-loop/main/skills/kaggle-loop/SKILL.md \
  -o ~/.claude/skills/kaggle-loop/SKILL.md
```

Then, in any directory you want to use as a Kaggle workspace:

```bash
export ANTHROPIC_API_KEY=sk-ant-...
mkdir my-comp && cd my-comp
claude
> /kaggle-loop https://www.kaggle.com/competitions/titanic
```

That's it. The bootstrap skill:

1. Detects the rest of the plugin isn't installed yet → `git clone` + `install.sh` to `~/.claude/plugins/claude-kaggle-loop/`
2. Asks once for seed knowledge ("target encoding works well on this comp", "watch out for date column timezone")
3. Downloads competition data, fills metadata, customizes verify.sh for the detected CV strategy
4. Runs a baseline, then kicks off `runtime/loop.py` in the background

From here on you can close Claude Code; the loop runs unattended.

### Manual install (if you prefer)

```bash
git clone https://github.com/ssssydney/claude-kaggle-loop ~/claude-kaggle-loop
cd ~/claude-kaggle-loop && ./install.sh
# Then in any kaggle workspace:
> /kaggle-autoloop https://www.kaggle.com/competitions/titanic
```

```bash
# Hours later, check progress
> /kaggle-status

# Submit your best CV iter
> /kaggle-submit

# Stop cleanly
> /kaggle-pause
```

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  Claude Code (untouched native machinery)                   │
│  CLAUDE.md │ Skills │ Hooks │ Auto Memory │ Slash Commands │
└─────────────────────────────────────────────────────────────┘
                              +
┌─────────────────────────────────────────────────────────────┐
│  claude-kaggle-loop — three thin layers                     │
│  ① state/attempts.jsonl  ← per-iter structured log         │
│  ② state/LEARNINGS.md    ← distilled cross-iter knowledge  │
│  ③ runtime/loop.py       ← outer driver (no UI, no DB)     │
└─────────────────────────────────────────────────────────────┘
```

The plugin doesn't reinvent any Claude Code primitive — every "permanent rule" is `CLAUDE.md`, every "domain knowledge" is a `SKILL.md`, every "dangerous-op block" is a hook. The new code is just three files: a structured JSONL log, a markdown knowledge file, and a Python driver that spawns fresh sessions per iteration and decides keep/revert.

Per-iteration flow (one of N=50 by default):

```
loop.py: git commit pre
     ↓
loop.py: spawn fresh `claude -p` (new session, no --resume)
     ↓
Claude Code: load CLAUDE.md + auto-injected loop state (anti-patterns, recent 3 iters)
     ↓
Claude Code: pick ONE focused change → edit train.py → run `bash verify.sh`
     ↓
loop.py: parse `METRIC cv=...` from verify output
     ↓
loop.py: keep (git tag iter-NNNN) | revert (git reset --hard pre)
     ↓
loop.py: append to attempts.jsonl, every 10 iters spawn consolidator → LEARNINGS.md
```

## Cost expectations

A 50-iter overnight run, with default Sonnet 4.6:
- $5–30 for tabular comps (most iters short)
- $50–200 for vision/NLP (longer training per iter)

To switch to Opus 4.7, edit `.claude-kaggle/config.json`:
```json
{"model": "claude-opus-4-7"}
```

Tip: run a 10-iter Sonnet exploration first; only switch to Opus once you've seen the loop is making sensible moves.

## Safety

- All "spending money" actions (Kaggle submit, GPU rent) require explicit user-driven slash commands
- All file edits outside `train.py` are blocked by `hooks/guard-edits.sh`
- Every iteration is git-tagged (`iter-0023`) — any iteration can be reverted
- Auto-revert triggers: NaN metric, score jump >0.05, holdout regresses while CV climbs (likely leakage), guard test fails

## Limitations and gotchas

- v0.1 is mainly tested on tabular competitions. Vision/NLP works in principle but each iter is slow (training time dominates), making the loop economy bad.
- `LEARNINGS.md` past iter 50 may need a manual compression pass — the consolidator does its best but very long histories are hard to summarize losslessly.
- Kaggle code competitions (9h runtime / 16GB memory environment) are not yet supported — that needs a dedicated skill to keep the agent's solutions within the deployment envelope.
- Apple Silicon: training large neural nets via MPS is finicky; for vision/NLP we recommend running the loop on a Linux box with a real GPU.

## FAQ

**Q: Can I run this without an API key, using my Claude.ai subscription?**
A: No. Using subscription credentials for headless / scripted runs risks the account being flagged. Get an API key.

**Q: Does the loop need to be running while I'm at the computer?**
A: No. After `/kaggle-start`, the loop is a background process. Close Claude Code, close the terminal, even reboot — when you come back, `/kaggle-status` shows you what happened, and `/kaggle-resume` continues if needed.

**Q: How do I pause and resume across machines?**
A: `state/` is just files. `git push state/` to a private branch, pull on the other machine, `/kaggle-resume`. There's no central server to coordinate — the state IS the source of truth.

**Q: Can I edit `train.py` myself between iterations?**
A: Yes. `/kaggle-pause`, edit, commit, `/kaggle-resume`. The loop will pick up from your edit as the new "iter N pre" baseline.

**Q: What if I want a completely different model architecture mid-loop?**
A: Just `/kaggle-pause`, replace `train.py` with your new architecture, commit, `/kaggle-resume`. The loop optimizes whatever's in `train.py` — it doesn't care what's there.

**Q: Will the loop ever submit to Kaggle on its own?**
A: No. Submissions are gated behind `/kaggle-submit` and require explicit y/N confirmation. The hooks block `kaggle competitions submit` from being called inside an iteration.

## Contributing

- New error patterns: copy the template in `skills/error-patterns/SKILL.md` "Pattern file template" section, fill in, PR.
- New competition-type playbooks: add a `skills/<comp-type>-playbook/` directory following `skills/tabular-playbook/`'s shape.
- Bug fixes / loop improvements: PRs welcome.

## License

MIT

## See also

- [DEVELOPMENT.md](DEVELOPMENT.md) — design rationale, internals, decision log
