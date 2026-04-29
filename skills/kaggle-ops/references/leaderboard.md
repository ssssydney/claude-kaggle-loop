# Leaderboard interpretation

## Public vs Private

| | Public LB | Private LB |
|---|---|---|
| Visible during competition | Yes | No |
| Computed on | typically 30% of test | typically 70% of test |
| Used for final ranking | No | Yes |
| Refresh cadence | every submission | revealed once at deadline |

## "Shake" risk

If your public LB rank is much higher than your CV would predict, you're probably overfitting to the public split. When the private LB is revealed, your rank may "shake down" significantly.

Symptoms of an overfit-to-public-LB submission:
- Your CV is mediocre but public LB is top-100
- You've made many submissions and are tuning against the LB delta
- Your public LB jumps significantly with each tweak

The defense: trust CV. When CV and public LB agree direction-wise, both go up or both stay flat. When they diverge, prefer CV.

## CV / LB calibration

A healthy iter looks like:
```
iter 20: cv=0.8492, holdout=0.8480, lb=0.847  (Δ_lb = +0.001 from prev)
iter 21: cv=0.8521, holdout=0.8511, lb=0.851  (Δ_lb = +0.004 from prev)
```

Both CV and LB move together with comparable magnitude. That's the signal you're improving the model, not just the validation procedure.

An unhealthy iter:
```
iter 22: cv=0.8540, holdout=0.8451, lb=0.844  (CV up, holdout down, LB down)
```

CV up but holdout/LB down → leakage. The outer loop should have caught this via the holdout check; if it kept the iter anyway, it's a bug in `verify.sh`.

## When to look at LB vs ignore it

- Look at LB to **calibrate** trust in CV. Submit your best CV every ~5 iters.
- Ignore LB to **decide** which iter to keep. The outer loop optimizes CV; LB is a sanity check, not a target.

## Reading the public leaderboard

```bash
kaggle competitions leaderboard -c <slug> --show | head -100
```

Look for:
- Top scores: theoretical ceiling for this competition
- Score density: if top 100 is within 0.001 of #1, the comp is highly competitive and tiny CV gains matter
- Top participants: experienced kagglers' baselines are public references for "what's achievable"

Do NOT scrape kernels for code to copy — that's against rules and (more importantly) won't teach the loop anything reusable.
