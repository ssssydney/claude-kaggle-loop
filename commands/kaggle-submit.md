---
description: Validate submission.csv and submit to Kaggle (consumes daily submission limit)
allowed-tools: Read, Bash, Edit
---

# /kaggle-submit

Submit `submission.csv` to the Kaggle competition. This consumes a daily submission slot — never call from inside the loop.

## Pre-flight checks

1. Confirm `submission.csv` exists in the repo root.
2. Confirm `data/sample_submission.csv` exists (format reference).
3. Read `COMPETITION.md` and extract the competition slug.
4. Confirm `~/.kaggle/kaggle.json` exists.
5. Confirm we're at a clean git state (no uncommitted changes to train.py). If not, abort and ask the user to commit or revert first — submission must be reproducible.

## Format validation

```python
import pandas as pd
sub = pd.read_csv("submission.csv")
sample = pd.read_csv("data/sample_submission.csv")
assert list(sub.columns) == list(sample.columns), "column mismatch"
assert len(sub) == len(sample), "row count mismatch"
assert sub.iloc[:, 0].equals(sample.iloc[:, 0]), "id column doesn't match"
assert not sub.isna().any().any(), "found NaN"
```

If any assertion fails, abort and surface the specific mismatch.

## Daily-limit check

```bash
kaggle competitions submissions -c <slug> --csv | head -20
```

Count submissions in the last 24h. If at or above the comp's daily limit, abort and tell the user how long until reset.

## Confirm with user

Show the user:
- Current iter from state (e.g., iter 23, cv=0.8521)
- Submission row count and a 5-row preview
- The submission message that will be used: `iter 23 cv=0.8521 <approach-slug>`

Ask: "Submit? (y/N)". If anything other than 'y' / 'yes', abort.

## Submit

```bash
kaggle competitions submit -c <slug> -f submission.csv -m "iter <N> cv=<float> <approach-slug>"
```

## Post-submit

1. Wait ~30s for Kaggle to score the submission.
2. Read latest score:
   ```bash
   kaggle competitions submissions -c <slug> --csv | head -2
   ```
3. Append to `state/attempts.jsonl` as a special-purpose row:
   ```json
   {"iter": <N>, "type": "lb_score", "lb_public": <float>, "submission_msg": "..."}
   ```
   (The loop ignores rows where `type != ...` is set, so this won't poison iter accounting.)
4. Print:
   ```
   ✓ Submitted (iter N).
     Public LB: 0.847
     Compare to CV: 0.8521 (Δ = -0.005, healthy)
     Submissions left today: K/5
   ```

If LB diverges sharply from CV (Δ > 0.01), warn the user about possible leakage / shake risk.

## What this does NOT do

- Submit silently (always confirm)
- Submit during a running loop iteration (the loop's hooks block `kaggle competitions submit`)
- Save the LB score back into `state/loop_state.json` as the optimization target — CV remains the target
