#!/usr/bin/env bash
# run_smoke.sh — end-to-end smoke test on sklearn iris.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"

# 1. Generate fake competition data from sklearn iris
python3 - <<'PY'
from pathlib import Path
import pandas as pd
from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split

iris = load_iris(as_frame=True)
df = iris.frame.rename(columns={"target": "target"})
df.insert(0, "id", range(len(df)))

train, test = train_test_split(df, test_size=0.3, stratify=df["target"], random_state=42)
Path("data").mkdir(exist_ok=True)
train.to_csv("data/train.csv", index=False)
test_no_target = test.drop(columns=["target"])
test_no_target.to_csv("data/test.csv", index=False)
sample = pd.DataFrame({"id": test["id"], "target": 0})
sample.to_csv("data/sample_submission.csv", index=False)
print(f"Wrote train={len(train)} test={len(test)} to data/")
PY

# 2. Init the project (use /kaggle-init flow, but inline since this is a test harness)
PLUGIN_ROOT="${PLUGIN_ROOT:-$HOME/.claude/plugins/claude-kaggle-loop}"
[ -d "$PLUGIN_ROOT" ] || { echo "FATAL: plugin not installed at $PLUGIN_ROOT — run install.sh first"; exit 2; }

cp "$PLUGIN_ROOT/templates/CLAUDE.md.tmpl" CLAUDE.md
cp "$PLUGIN_ROOT/templates/COMPETITION.md.tmpl" COMPETITION.md
cp "$PLUGIN_ROOT/templates/GOAL.md.tmpl" GOAL.md
cp "$PLUGIN_ROOT/templates/verify.sh.tmpl" verify.sh && chmod +x verify.sh
cp "$PLUGIN_ROOT/templates/train.py.tmpl" train.py
mkdir -p state .claude
touch .claude/kaggle-loop.enabled
sed "s|{{PLUGIN_ROOT}}|$PLUGIN_ROOT|g" "$PLUGIN_ROOT/templates/settings.json.tmpl" > .claude/settings.json

# 3. Tweak COMPETITION.md / GOAL.md so the agent has correct context
cat > COMPETITION.md <<'MD'
# Competition: iris-toy (smoke test)

URL: (fake)

## Type
- [x] Tabular classification

## Evaluation metric
Accuracy. Direction: maximize.

## Submission format
id,target
0,0
1,0
...

## Constraints
- No external data
- No pre-trained models
- This is a smoke test, not a real comp
MD

cat > GOAL.md <<'MD'
# Goal
Beat baseline by any positive amount in 5 iterations.
## Verify command
`bash verify.sh`
MD

# 4. Make the baseline metric extraction work for accuracy not roc-auc
python3 -c "
import re
text = open('train.py').read()
text = text.replace('roc_auc_score', 'accuracy_score').replace('predict_proba(X.iloc[va_idx])[:, 1]', 'predict(X.iloc[va_idx])')
text = text.replace('predict_proba(X_test)[:, 1]', 'predict(X_test)')
open('train.py', 'w').write(text)
"

# 5. Initial git
git init -q
git add -A
git commit -q -m "Smoke test: initialize iris toy"

# 6. Run the loop with low caps
cat > .claude-kaggle/config.json 2>/dev/null <<JSON || mkdir -p .claude-kaggle && cat > .claude-kaggle/config.json <<JSON
{
  "max_iterations": 5,
  "max_cost_usd": 1.0,
  "max_no_improvement_streak": 3,
  "consolidate_every_n": 3,
  "session_timeout_sec": 600,
  "model": "claude-sonnet-4-6"
}
JSON

# 7. Run baseline once for the iter-0 row
echo "=== Baseline ==="
bash verify.sh 2>&1 | tee /tmp/baseline.out
BASELINE_CV=$(grep "^METRIC cv=" /tmp/baseline.out | tail -1 | sed 's/METRIC cv=//')
echo "Baseline CV: $BASELINE_CV"

# 8. Hand off to the loop
[ -n "${ANTHROPIC_API_KEY:-}" ] || { echo "FATAL: ANTHROPIC_API_KEY not set"; exit 2; }
python3 "$PLUGIN_ROOT/runtime/loop.py"

# 9. Verify it produced sensible output
[ -f state/attempts.jsonl ] || { echo "FAIL: state/attempts.jsonl missing"; exit 1; }
[ -f state/loop_state.json ] || { echo "FAIL: state/loop_state.json missing"; exit 1; }

ITERS=$(wc -l < state/attempts.jsonl | tr -d ' ')
BEST=$(python3 -c "import json; print(json.load(open('state/loop_state.json'))['best_metric'])")

echo "=== Smoke test result ==="
echo "Iterations:    $ITERS"
echo "Baseline CV:   $BASELINE_CV"
echo "Best CV:       $BEST"

# Pass if we ran ≥3 iters and best is finite
python3 -c "
import json, math
state = json.load(open('state/loop_state.json'))
best = state['best_metric']
assert math.isfinite(best), f'best metric not finite: {best}'
assert state['iter'] >= 3, f'too few iters: {state[\"iter\"]}'
print('SMOKE TEST PASSED')
"
