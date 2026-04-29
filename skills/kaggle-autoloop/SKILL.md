---
name: kaggle-autoloop
description: Use when the user provides a Kaggle competition URL and wants to start an autoresearch loop on it from scratch. Triggers on phrases like "start a loop on this Kaggle comp", "run claude on https://kaggle.com/competitions/...", or when the user shares a Kaggle URL alongside an empty/near-empty working directory. This is the one-shot entry point: it initializes the project, captures the user's seed knowledge, and starts the loop.
---

# Kaggle Autoloop — One-Shot Entry

## When this skill triggers

The user wants to "set up everything and start running" with minimum ceremony. They give you:
- A Kaggle competition URL (required)
- Some initial experience / seed knowledge (optional but recommended)

You do everything else — download data, fill metadata, set up state, kick off the loop.

## What you must do

Run these phases in order. Stop and ask the user only when explicitly required below.

### Phase 1 — Validate inputs

1. Extract the competition slug from the URL. Format: `https://www.kaggle.com/competitions/<slug>` or `https://www.kaggle.com/c/<slug>`.
2. Confirm `~/.kaggle/kaggle.json` exists. If not, stop and tell the user to set it up — do not attempt to create it.
3. Confirm `ANTHROPIC_API_KEY` is set in the environment. If not, stop and remind the user (NEVER use a subscription/login session for headless runs).
4. Confirm the working directory is either empty OR is already a `/kaggle-init`-ed project (if so, switch to "resume" path — see Phase 5b).

### Phase 2 — Initialize project (delegates to /kaggle-init)

Run the `/kaggle-init` slash command flow. After it completes, the working directory has:
- `CLAUDE.md`, `COMPETITION.md`, `GOAL.md`, `verify.sh`, `train.py` (templates)
- `state/`, `.claude/` directories
- A first git commit

### Phase 3 — Auto-fill metadata

Use the Kaggle CLI to populate the templates as much as possible without asking the user:

```bash
# Get competition metadata
kaggle competitions list -s "<slug>" --csv > /tmp/_meta.csv
kaggle competitions files -c <slug>
kaggle competitions download -c <slug> -p data/
unzip -o data/*.zip -d data/ && rm -f data/*.zip
```

Fill `COMPETITION.md`:
- Name, URL (verbatim from input)
- Type: detect from data shape — CSV files with target column → tabular; image dirs → vision; text dataset → NLP. Mark with `[x]`.
- Evaluation metric: extract from competition rules (kaggle CLI doesn't expose this directly; use `kaggle competitions list` output, or fall back to asking the user **once**).
- Submission format: copy first 3 lines of `data/sample_submission.csv` into the file.
- Deadline: from `kaggle competitions list -s <slug>`.

Fill `GOAL.md`:
- Target metric: best CV score the user wants (default to "beat baseline by 0.02"; ask the user if they have a stronger target).
- Verify command: `bash verify.sh` (default).

### Phase 4 — Capture seed knowledge

Ask the user **once**:

> "Any initial experience or domain knowledge you want me to seed the loop with? E.g. 'this competition has known time leakage in the public LB', 'target encoding works well here', 'avoid neural nets — runtime is the bottleneck'. Reply 'none' to skip."

If the user provides text, write it into `state/LEARNINGS.md` under a new section:

```markdown
## Seed knowledge (user-provided, iter 0)
- <each line of user input as a bullet>
```

These become first-class hypotheses the loop will respect from iter 1.

### Phase 5 — Customize verify.sh for this comp's CV

The default `verify.sh` template has a placeholder CV strategy. Adjust based on the competition type:

- **Time series** → ensure `TimeSeriesSplit` is used (edit the cv.py the template references)
- **Grouped data** → `GroupKFold` on the group column (require user to confirm group column name)
- **Imbalanced classification** → `StratifiedKFold`
- **Otherwise** → 5-fold KFold

Confirm with the user **once** which CV strategy applies if it's not obvious from data inspection.

### Phase 5b — Resume path (if Phase 1 detected an existing project)

Skip Phases 2–5. Just confirm with the user: "Existing project detected (iter N, best metric X). Resume?" If yes, run `/kaggle-resume`. If no, abort and tell the user to remove or rename the existing project first.

### Phase 6 — Baseline run

Run `bash verify.sh` once on the template train.py. If it fails:
- If the template train.py needs adaptation to the competition (column names, target name) — make those edits manually based on `data/sample_submission.csv` and `data/train.csv`.
- If it still fails after reasonable adjustment, surface the error to the user.

If it succeeds and emits `METRIC cv=...`, that's the iter-0 baseline. Append it to `state/attempts.jsonl`.

### Phase 7 — Start the loop

Run `/kaggle-start`. This spawns `runtime/loop.py` as a background process and writes the PID to `state/loop.pid`.

Tell the user:
- Loop is running. Use `/kaggle-status` to check progress.
- Use `/kaggle-pause` to stop cleanly; `/kaggle-resume` to continue.
- Logs are in `state/loop.log`.
- Cost is tracked in `state/loop_state.json`.

## Inputs you should NEVER ask the user for

- Kaggle username / API key (it's already at `~/.kaggle/kaggle.json` if they set it up)
- Anthropic API key (it's an env var)
- Whether to create a git repo (just do it if missing)
- Whether to commit the templates (just do it)

## Inputs you MUST ask the user for, exactly once

- Seed knowledge (Phase 4)
- CV strategy if ambiguous (Phase 5)
- Evaluation metric if Kaggle API doesn't expose it (Phase 3)

## Failure modes — do not silently fall through

- `~/.kaggle/kaggle.json` missing → STOP, tell user, do not proceed
- `ANTHROPIC_API_KEY` missing → STOP, tell user, do not proceed
- Competition data download fails → STOP, surface the kaggle CLI error verbatim
- Working directory has unrelated files → STOP, do not nuke the user's work
