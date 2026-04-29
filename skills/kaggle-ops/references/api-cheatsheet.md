# Kaggle CLI Cheatsheet

## Setup (user does this once, NOT in the loop)

1. https://www.kaggle.com/settings → "Create New API Token" → downloads `kaggle.json`
2. `mkdir -p ~/.kaggle && mv ~/Downloads/kaggle.json ~/.kaggle/ && chmod 600 ~/.kaggle/kaggle.json`
3. `pip install kaggle`

If `kaggle` is not on PATH or `~/.kaggle/kaggle.json` is missing, stop and tell the user — do not attempt to set this up from inside an iteration.

## Commands you'll actually use

### Get competition slug from URL

```
https://www.kaggle.com/competitions/<slug>/...
                                   ^^^^^^
```

For example: `titanic`, `house-prices-advanced-regression-techniques`.

### Inspect competition

```bash
kaggle competitions list -s <keyword>            # search
kaggle competitions files -c <slug>              # list data files
kaggle competitions download -c <slug> -p data/  # download all data
```

### Submissions

```bash
kaggle competitions submissions -c <slug>        # your past submissions
kaggle competitions leaderboard -c <slug> --show # public LB top
```

### Submit (NEVER call this from inside the loop)

```bash
# Only inside /kaggle-submit, after format validation, after user confirmation
kaggle competitions submit -c <slug> -f submission.csv -m "<commit-msg-style description>"
```

The `-m` message is searchable in your submission history — make it informative (`iter 23 cv 0.8521 target encoding`).

### Datasets (if competition allows external data)

```bash
kaggle datasets list -s <keyword>
kaggle datasets download <user>/<dataset> -p data/external/
```

## Auth troubleshooting

If you see `401 Unauthorized` or `Could not find kaggle.json`:

1. Check `ls -la ~/.kaggle/kaggle.json` — must exist and be `chmod 600`.
2. Check `kaggle config view` — should print username and key fingerprint.
3. If still failing, the user needs to regenerate the token at https://www.kaggle.com/settings — do not auto-fix.

## Rate limits

- Submissions: typically 5/day per competition (some have different limits — check the competition rules).
- API calls: not rate-limited for normal usage; bulk downloading thousands of datasets isn't this loop's concern.
