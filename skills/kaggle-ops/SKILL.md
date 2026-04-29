---
name: kaggle-ops
description: Use when interacting with the Kaggle API — downloading competition data, checking the leaderboard, validating a submission file format, or preparing a submission. Trigger on any task involving the kaggle CLI, kagglehub, or Kaggle competition URLs. Submitting itself is gated — never call `kaggle competitions submit` directly; the user must run `/kaggle-submit`.
---

# Kaggle Operations

## When to use

- Downloading a competition's data files (`kaggle competitions download`)
- Listing or reading recent submissions (`kaggle competitions submissions -c <slug>`)
- Reading the leaderboard
- Validating that submission.csv matches sample_submission.csv format

## Detail references

- `references/api-cheatsheet.md` — kaggle CLI commands you'll actually use
- `references/submission.md` — format validation, daily limits, public/private split awareness
- `references/leaderboard.md` — how to interpret public LB vs your CV

## Hard rules

- ALWAYS validate submission format against sample_submission.csv before any submission attempt.
- NEVER submit during automated iterations. Submitting is a `/kaggle-submit` action and consumes daily limit.
- Daily submission limit is typically 5 — treat each as expensive feedback. Do not "burn submissions" to test ideas; CV is the optimization target.
- NEVER paste your `kaggle.json` contents into a chat or commit it. The user has it at `~/.kaggle/kaggle.json` already.
- If `~/.kaggle/kaggle.json` is missing, surface that to the user and stop — do not attempt to set it up automatically.
