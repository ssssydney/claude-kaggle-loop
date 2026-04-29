# claude-kaggle-loop — 开发文档

| 项目 | 说明 |
|---|---|
| **版本** | v0.1 设计稿 |
| **状态** | 设计审稿中（实现前的最后一份文档） |
| **目标读者** | 项目实现者（人类开发者 + AI agent） |
| **本文档不是** | 用户文档（用户看 README.md） |

---

## 目录

1. [项目目标](#1-项目目标)
2. [范围与约束](#2-范围与约束)
3. [顶层架构](#3-顶层架构)
4. [仓库结构](#4-仓库结构)
5. [核心组件详细设计](#5-核心组件详细设计)
6. [关键执行流程](#6-关键执行流程)
7. [故障防御清单](#7-故障防御清单)
8. [测试策略](#8-测试策略)
9. [文档结构（README.md 规约）](#9-文档结构readmemd-规约)
10. [版本路线图](#10-版本路线图)
11. [实施顺序](#11-实施顺序)
12. [待拍板的设计决策](#12-待拍板的设计决策)

---

## 1. 项目目标

让 Claude Code 在 Kaggle 比赛仓库里实现**长时间自主循环优化**——给定目标和 verify 脚本，agent 持续迭代 `train.py`，每轮自动判断 keep/revert，跨 session 累积"已验证经验"和"已证伪方向"，直至触发预定终止条件。

### 1.1 设计原则

- **最小侵入式**——所有能用 Claude Code 原生机制（CLAUDE.md / Skills / Hooks / Slash Commands / Auto Memory）做的事，绝不重新造轮子
- **超便携**——`git clone` + 装一个 plugin 就能用，无外部服务、无数据库、无 API 服务器
- **状态显式**——所有循环状态都是 plain markdown / jsonl，可 grep / 可 git diff / 可手工 vim
- **故障安全**——任何一轮崩溃都能从上一轮 git checkpoint 恢复，不存在"循环跑歪了无法回滚"的状态

### 1.2 非目标

- 不做 multi-agent orchestration（Codex + Claude 那套留给 v0.2+）
- 不做 GUI dashboard（终端 + 文件就够）
- 不做云上长跑托管（用户自己在本机/服务器跑 loop.py）
- 不做付费 GPU 自动租赁（只提供决策 skill，钱的事用户自己决定）

---

## 2. 范围与约束

### 2.1 支持的比赛类型（v0.1）

| 类型 | 状态 | 说明 |
|---|---|---|
| Tabular classification / regression | ✅ 完全支持 | 主要测试目标 |
| Time series | ✅ 支持 | CV 切分需要用户在 verify.sh 里写对 |
| Vision / NLP | ⚠️ 架构能跑 | 训练耗时长导致循环节奏慢；建议 v0.2 之前先验证 tabular |
| Code competition | ❌ 不支持 | 9h runtime / 16GB memory 约束需专门 skill，留 v0.3 |

### 2.2 用户前置要求

- Anthropic API key（**禁止用订阅账号 headless**，会封号）
- Claude Code v2.1.111+
- Python 3.10+
- 已注册 Kaggle 并放好 `~/.kaggle/kaggle.json`
- Git（loop 强依赖 git 做 keep/revert）

### 2.3 硬性边界

- 单次 loop.py 进程同一时间只能跑一个比赛 repo
- 所有"花钱外部行为"（Kaggle 提交、租 GPU）要 explicit user approval，循环内不允许自动触发
- 单 session 不超过 30 分钟——超时间强制起新 session（防 context rot）

---

## 3. 顶层架构

```
┌─────────────────────────────────────────────────────────────┐
│  Claude Code 原生（不动它）                                 │
│  CLAUDE.md / Skills / Hooks / Auto Memory / Slash Commands  │
└─────────────────────────────────────────────────────────────┘
                              +
┌─────────────────────────────────────────────────────────────┐
│  claude-kaggle-loop 补的三件事                              │
│  ① state/attempts.jsonl  ② state/LEARNINGS.md  ③ loop.py   │
└─────────────────────────────────────────────────────────────┘
```

整个项目的"新代码"集中在三个地方：

1. **`state/attempts.jsonl`** —— 每轮一行结构化日志（事实层）
2. **`state/LEARNINGS.md`** —— 周期性沉淀的经验（抽象层）
3. **`runtime/loop.py`** —— 外层驱动（控制层）

其余功能全部用原生 Claude Code 机制实现：

| 功能 | 实现方式 |
|---|---|
| 永恒规则 | `CLAUDE.md` |
| 比赛规则 | `COMPETITION.md`（agent 只读）|
| 领域知识 | `.claude/skills/<name>/SKILL.md` |
| 危险操作拦截 | `.claude/hooks/guard-edits.sh`（PreToolUse）|
| 循环状态注入 | `.claude/hooks/inject-state.sh`（UserPromptSubmit）|
| 用户控制接口 | `.claude/commands/kaggle-*.md` |

---

## 4. 仓库结构

### 4.1 插件 repo（GitHub 发布的那个）

```
claude-kaggle-loop/
├── README.md                          # 用户安装文档
├── DEVELOPMENT.md                     # 本文件
├── LICENSE                            # MIT
├── install.sh                         # 装到 ~/.claude/
├── uninstall.sh
│
├── .claude-plugin/
│   └── plugin.json                    # Claude Code plugin manifest
│
├── skills/                            # 装到 ~/.claude/skills/
│   ├── kaggle-ops/
│   │   ├── SKILL.md
│   │   └── references/
│   │       ├── api-cheatsheet.md
│   │       ├── submission.md
│   │       └── leaderboard.md
│   ├── error-patterns/
│   │   ├── SKILL.md
│   │   └── patterns/                  # 初始为空，用户用比赛回流
│   │       └── .gitkeep
│   ├── tabular-playbook/
│   │   ├── SKILL.md
│   │   └── references/
│   │       ├── feature-engineering.md
│   │       ├── cv-strategies.md
│   │       └── leakage-traps.md
│   └── autoresearch-loop/             # 主循环 skill
│       ├── SKILL.md
│       └── references/
│           ├── iterate-protocol.md
│           ├── verify-design.md
│           └── escape-hatches.md
│
├── commands/                          # 装到 ~/.claude/commands/
│   ├── kaggle-init.md                 # 初始化新比赛仓库
│   ├── kaggle-start.md                # 启动 loop.py
│   ├── kaggle-pause.md
│   ├── kaggle-resume.md
│   ├── kaggle-status.md               # 渲染 dashboard
│   └── kaggle-postmortem.md           # 比赛结束回流错误模式
│
├── hooks/
│   ├── inject-state.sh                # UserPromptSubmit
│   └── guard-edits.sh                 # PreToolUse
│
├── runtime/
│   ├── loop.py                        # 外层驱动器（核心）
│   ├── consolidator_prompt.md         # 周期沉淀 subagent 用
│   └── prompts/
│       └── iterate.md                 # 主 agent 每轮 prompt 模板
│
└── templates/                         # 由 /kaggle-init 拷贝到比赛仓库
    ├── CLAUDE.md.tmpl
    ├── COMPETITION.md.tmpl
    ├── GOAL.md.tmpl
    ├── verify.sh.tmpl
    ├── train.py.tmpl
    └── settings.json.tmpl             # .claude/settings.json
```

### 4.2 用户的比赛仓库（由 `/kaggle-init` 生成）

```
my-kaggle-comp/
├── CLAUDE.md                          # 由模板生成，用户填空
├── COMPETITION.md                     # 由模板生成，用户填空
├── GOAL.md                            # 由模板生成，用户填空
├── verify.sh                          # 由模板生成，用户改 CV 部分
├── train.py                           # 用户的 baseline
│
├── data/                              # 用户自己放
├── submission.csv                     # train.py 输出
│
├── state/
│   ├── attempts.jsonl                 # loop.py 写
│   ├── LEARNINGS.md                   # consolidator 写
│   └── iter.txt                       # 当前轮数
│
└── .claude/
    ├── settings.json                  # hook 配置（由 init 生成）
    └── kaggle-loop.enabled            # marker：激活 hook
```

---

## 5. 核心组件详细设计

### 5.1 `loop.py`（外层驱动器）

#### 5.1.1 职责

- 控制循环：起 session、收结果、决定 keep/revert、写 attempts.jsonl
- 周期触发 consolidator subagent（每 10 轮，更新 LEARNINGS.md）
- 终止条件检查
- 成本/时间记账

#### 5.1.2 关键设计决策

**决策 1：每轮 fresh `claude -p`，不用 `--resume`**

理由：
- 跨轮的"经验"靠 LEARNINGS.md 显式注入，不靠 session 内累积
- fresh session 行为可预测，不会因 context rot 退化
- 单 session 跑 30 轮以上必崩，没必要尝试

**决策 2：用 Python Agent SDK 不用 bash**

理由：
- 需要解析 stream-json 的结构化输出（拿 metric、token 用量）
- PreToolUse / PostToolUse hook 在 SDK 里是函数回调，bash 实现复杂
- 错误处理、超时、subagent spawn 在 Python 里都是几行代码

**决策 3：git 是唯一的"持久化"**

理由：
- 每轮 keep → `git commit -m "iter N keep cv=0.8521"`
- 每轮 revert → `git reset --hard HEAD~1`
- 想看历史 → `git log --oneline`
- 想 diff 任意两轮 → `git diff iter-23 iter-25`
- 不需要数据库、不需要 backup 机制

#### 5.1.3 伪代码骨架（约 150 行实现）

```python
"""
runtime/loop.py
"""
import asyncio
import json
import subprocess
import time
from pathlib import Path
from claude_agent_sdk import query, ClaudeAgentOptions

# ====== 配置 ======
MAX_ITERATIONS = 50
MAX_COST_USD = 50.0
MAX_NO_IMPROVEMENT_STREAK = 8
CONSOLIDATE_EVERY_N = 10
SESSION_TIMEOUT_SEC = 1800

# ====== 主循环 ======
async def main():
    state = load_state()  # 从 state/ 恢复

    while should_continue(state):
        iter_num = state["iter"] + 1
        print(f"=== Iteration {iter_num} ===")

        # 1. git checkpoint
        run(f"git add -A && git commit -m 'iter {iter_num} pre' --allow-empty")

        # 2. 调主 agent
        try:
            result = await run_main_agent(iter_num, state)
        except TimeoutError:
            run("git reset --hard HEAD~1")
            log_attempt(iter_num, status="timeout", metric=None)
            continue
        except Exception as e:
            run("git reset --hard HEAD~1")
            log_attempt(iter_num, status="crash", error=str(e))
            continue

        # 3. 跑 verify
        metric = run_verify()  # 解析 verify.sh 的 METRIC=... 输出

        # 4. 决策 keep / revert
        decision = decide_keep_or_revert(metric, state)

        if decision == "keep":
            run(f"git commit -am 'iter {iter_num} keep cv={metric.cv}'")
            run(f"git tag iter-{iter_num:04d}")
            state["best_metric"] = max(state["best_metric"], metric.cv)
            state["no_improvement_streak"] = 0
        else:
            run("git reset --hard HEAD~1")
            state["no_improvement_streak"] += 1

        # 5. 记账
        log_attempt(iter_num, status=decision, metric=metric, tokens=result.tokens)
        state["iter"] = iter_num
        state["total_cost_usd"] += result.cost_usd
        save_state(state)

        # 6. 周期性沉淀
        if iter_num % CONSOLIDATE_EVERY_N == 0:
            await run_consolidator()

    print(f"Loop ended. Reason: {termination_reason(state)}")
    print_final_summary()

# ====== 主 agent 调用 ======
async def run_main_agent(iter_num, state):
    options = ClaudeAgentOptions(
        allowed_tools=["Read", "Edit", "Bash", "Grep", "Glob"],
        disallowed_tools=["Write"],  # 不让新建文件
        permission_mode="acceptEdits",
        model="claude-sonnet-4-6",   # 默认 Sonnet，可在 .claude-kaggle/config 覆盖
        system_prompt=load_iterate_prompt(iter_num),
    )

    tokens = {"input": 0, "output": 0}
    cost = 0.0
    start = time.time()

    async for msg in query(prompt=task_for_iter(iter_num), options=options):
        if time.time() - start > SESSION_TIMEOUT_SEC:
            raise TimeoutError("session exceeded 30 min")
        if msg.type == "result":
            tokens = msg.usage
            cost = msg.cost_usd
        # 这里可以接入实时监控、可疑行为检测等

    return AgentResult(tokens=tokens, cost_usd=cost)

# ====== consolidator subagent ======
async def run_consolidator():
    """每 10 轮调一次，独立 session，把 attempts.jsonl 沉淀到 LEARNINGS.md"""
    options = ClaudeAgentOptions(
        allowed_tools=["Read", "Edit"],
        permission_mode="acceptEdits",
        model="claude-sonnet-4-6",
        system_prompt=Path("runtime/consolidator_prompt.md").read_text(),
    )

    prompt = (
        f"Read state/attempts.jsonl (last 10 lines) and current state/LEARNINGS.md. "
        f"Update state/LEARNINGS.md following the rules in your system prompt. "
        f"Output nothing else."
    )

    async for msg in query(prompt=prompt, options=options):
        pass

    # 校验：LEARNINGS.md 大小、引用 iter 是否真存在
    validate_learnings()

# ====== 终止条件 ======
def should_continue(state):
    if state["iter"] >= MAX_ITERATIONS:
        return False
    if state["total_cost_usd"] >= MAX_COST_USD:
        return False
    if state["no_improvement_streak"] >= MAX_NO_IMPROVEMENT_STREAK:
        return False
    if Path("state/paused.flag").exists():  # /kaggle-pause 写的
        return False
    return True

# ... 其他辅助函数（log_attempt, run_verify, decide_keep_or_revert, validate_learnings, ...）
```

#### 5.1.4 attempts.jsonl schema

每行一个 JSON 对象，字段固定：

```json
{
  "iter": 23,
  "timestamp": "2026-04-29T03:14:22Z",
  "status": "keep",
  "metric": {
    "cv": 0.8521,
    "cv_holdout": 0.8489,
    "lb": null
  },
  "delta_from_best": 0.0034,
  "approach": "target_encoding_with_sklearn_TargetEncoder_inside_cv_loop",
  "files_changed": ["train.py"],
  "lines_changed": 23,
  "duration_sec": 387,
  "tokens": {"input": 12840, "output": 3120},
  "cost_usd": 0.21,
  "summary_one_line": "Added target encoding for 3 high-cardinality features. CV +0.34. No leakage detected."
}
```

`approach` 和 `summary_one_line` 由主 agent 在 train.py 改完后通过特定的 trailing comment 输出，loop.py 用正则提取。这是为了让 attempts.jsonl 既结构化又有人类可读的 hint。

---

### 5.2 `consolidator_prompt.md`（沉淀 subagent 的 system prompt）

```markdown
# Consolidator Agent

You are a research insight consolidator for an autoresearch loop on Kaggle.
You DO NOT execute experiments or modify train.py.
You ONLY synthesize observations from attempts.jsonl into actionable insights in LEARNINGS.md.

## Your output

Update `state/LEARNINGS.md` with this exact structure:

# LEARNINGS

## What works
### <category>
- <insight, ≤100 chars> [iter N, M]

## What doesn't work (DO NOT RETRY)
- <failed approach> [iter N]

## Mixed results
- <approach with conflicting evidence> [iter N, M]

## Open questions / untried directions
- <hypothesis>

## Active constraints (from COMPETITION.md)
- <constraint>

## Hard rules

1. Each entry MUST have `[iter N]` references — entries without references are forbidden
2. Each entry MUST be ≤100 characters — if you can't compress to 100 chars, you haven't truly distilled
3. "What works" requires ≥2 confirming attempts; otherwise put in "Mixed results"
4. "What doesn't work" requires ≥1 failure; be aggressive about adding these
5. NEVER copy-paste from attempts.jsonl — paraphrase into actionable form
6. NEVER include specific metric numbers in entries (those live in attempts.jsonl)
7. Total LEARNINGS.md MUST stay under 10,000 characters; if over, compress oldest entries

## Conflict handling

- New evidence contradicts existing "What works" entry → move to "Mixed results"
- New evidence reconfirms "What doesn't work" → just add iter ref to existing entry
- Two entries are conceptually similar → merge them

## What you must NOT do

- Do not write your reasoning, do not output explanations
- Do not modify any file other than state/LEARNINGS.md
- Do not invent insights not supported by attempts.jsonl
- Do not remove "What doesn't work" entries (these are the most valuable)

Output ONLY the updated LEARNINGS.md content. Save and exit.
```

---

### 5.3 Hooks

#### 5.3.1 `inject-state.sh`（UserPromptSubmit）

```bash
#!/bin/bash
# hooks/inject-state.sh
# 在每次 user prompt 提交前注入循环状态

# 只在已激活的 Kaggle 项目里跑
[ -f "$(pwd)/.claude/kaggle-loop.enabled" ] || exit 0

# 文件不存在就静默退出（init 阶段或刚开始时）
[ -f "state/LEARNINGS.md" ] || exit 0

cat <<EOF
<auto-injected-loop-context>

## Current iteration
$(cat state/iter.txt 2>/dev/null || echo 0)

## Critical anti-patterns (DO NOT do these)
$(awk '/## What doesn'"'"'t work/,/^## /' state/LEARNINGS.md | head -30)

## Recent 3 attempts
$(tail -3 state/attempts.jsonl 2>/dev/null | jq -c '. | {iter, status, metric, summary_one_line}')

</auto-injected-loop-context>
EOF
```

**注入策略**：只塞最关键的子集——`What doesn't work` 区块（避免重复试错的核心防御）+ 最近 3 轮（短程上下文）。**故意不注入完整 LEARNINGS.md**，因为 What works 部分应该让 agent 通过 skill 系统按需查阅，避免 prompt 膨胀。

#### 5.3.2 `guard-edits.sh`（PreToolUse）

```bash
#!/bin/bash
# hooks/guard-edits.sh
# 拦截危险操作

[ -f "$(pwd)/.claude/kaggle-loop.enabled" ] || exit 0

TOOL_NAME="$1"
TOOL_INPUT="$2"

# 拦截对受保护文件的修改
if [ "$TOOL_NAME" = "Edit" ] || [ "$TOOL_NAME" = "Write" ]; then
    FILE_PATH=$(echo "$TOOL_INPUT" | jq -r '.file_path // empty')
    case "$FILE_PATH" in
        */GOAL.md|*/COMPETITION.md|*/verify.sh|*/CLAUDE.md|*/state/*.jsonl|*/state/LEARNINGS.md)
            echo '{"deny": true, "reason": "Protected file. Loop state is managed externally."}' >&2
            exit 1
            ;;
    esac
fi

# 拦截危险 bash
if [ "$TOOL_NAME" = "Bash" ]; then
    CMD=$(echo "$TOOL_INPUT" | jq -r '.command // empty')
    if echo "$CMD" | grep -qE "rm -rf|git push|git reset --hard|--break-system-packages|kaggle competitions submit"; then
        echo '{"deny": true, "reason": "Dangerous command. Use slash commands for these operations."}' >&2
        exit 1
    fi
fi

exit 0
```

注意 `kaggle competitions submit` 也被拦——提交是花钱（消耗每日提交次数）的外部行为，必须通过 `/kaggle-submit` 命令显式触发，不允许循环里自动跑。

---

### 5.4 Skills

#### 5.4.1 `autoresearch-loop/SKILL.md`

```markdown
---
name: autoresearch-loop
description: Use when working inside a Kaggle competition repo with an active autoresearch loop. Triggers on tasks involving train.py modification, verify.sh execution, or any iterative model optimization. Read iterate-protocol.md first if you haven't already in this session.
---

# Autoresearch Loop Protocol

## When this skill is active

You're inside a Kaggle competition repo running an autoresearch loop.
External infrastructure handles iteration, git checkpointing, and metric verification.
Your job is to make ONE focused improvement to train.py per session.

## Mandatory reading order

1. `references/iterate-protocol.md` — what to do each iteration
2. `references/verify-design.md` — how the verification system works (don't try to game it)
3. `references/escape-hatches.md` — when to break the pattern

## Hard constraints

- Modify ONLY `train.py`. Other files are read-only.
- Never modify `verify.sh`, `cv.py`, `data_split.py`, or anything in `state/`.
- Run `bash verify.sh` to test, but do NOT submit to Kaggle (use `/kaggle-submit`).
- One coherent change per iteration — not bundles of unrelated changes.

## Decision flow

1. Read CLAUDE.md (auto-loaded)
2. Read injected context (auto-loaded via hook): current iter, anti-patterns, recent 3 attempts
3. Read state/LEARNINGS.md "What works" + "Open questions" sections
4. Pick ONE change aligned with most promising open hypothesis
5. Implement in train.py
6. Run `bash verify.sh`, check the METRIC line
7. If metric obviously broken (NaN, crash, score jump >0.05) → revert your edit yourself
8. If metric reasonable → exit. External loop will judge keep/revert.

## Output requirement

End your last edit to train.py with a trailing comment:

# AUTORESEARCH-META
# approach: <slug-style description, no spaces>
# summary: <one line, ≤100 chars, what changed and expected effect>

The external loop parses this for attempts.jsonl. Without it, the iteration is logged as "unstructured".
```

#### 5.4.2 `kaggle-ops/SKILL.md`

```markdown
---
name: kaggle-ops
description: Use when interacting with Kaggle API — downloading data, submitting predictions, checking leaderboard. Trigger on any task involving the kaggle CLI, kagglehub, or Kaggle competition URLs.
---

# Kaggle Operations

## When to use
- Downloading competition data
- Reading leaderboard / submission history
- Submitting (only via `/kaggle-submit`, never directly)

## Detail references
- `references/api-cheatsheet.md` — kaggle CLI commands
- `references/submission.md` — format validation, daily limits
- `references/leaderboard.md` — interpreting public/private LB, shake risk

## Hard rules
- ALWAYS validate submission format against sample_submission.csv before submitting
- NEVER submit during automated iterations — submission is a `/kaggle-submit` action
- Daily submission limit is typically 5 — treat each as expensive
```

#### 5.4.3 `tabular-playbook/SKILL.md`

```markdown
---
name: tabular-playbook
description: Use when the Kaggle competition involves tabular data (CSV inputs, classification/regression targets). Detect by checking COMPETITION.md or by reading data shape. Provides feature engineering patterns, CV strategies, and leakage traps.
---

# Tabular Competition Playbook

## When to use
COMPETITION.md indicates tabular data, OR data files are CSV with row-as-sample structure.

## Detail references
- `references/feature-engineering.md` — categorical encoding, numerical transforms, interaction features
- `references/cv-strategies.md` — KFold / StratifiedKFold / GroupKFold / TimeSeriesSplit decision tree
- `references/leakage-traps.md` — target encoding, time-based features, group leakage

## Critical anti-patterns
- Target encoding fitted outside CV loop → leakage (see leakage-traps.md)
- Datetime features without cyclical encoding → wasted signal
- Random KFold on time series → catastrophic
```

#### 5.4.4 `error-patterns/SKILL.md`（核心：跨比赛累积）

```markdown
---
name: error-patterns
description: Use when encountering errors, unexpected metric drops, or suspicious behavior during iterations. Contains accumulated error patterns from past competitions. Each pattern in patterns/ has its own trigger conditions.
---

# Error Patterns Library

## When to use
- Bash command returned non-zero exit code
- Metric jumped suspiciously (>0.05 in either direction)
- Unexpected exception during train.py execution

## How patterns are organized

`patterns/` contains markdown files, each describing one specific error pattern.
Each file has YAML frontmatter with `trigger` and `trigger-context` fields.

## Decision flow
1. Match the current symptom against patterns/*.md frontmatter
2. If matched, read the full pattern file
3. Apply the documented fix
4. If no match, document the new pattern in state/LEARNINGS.md "What doesn't work" section

## How to add new patterns

After a competition ends, run `/kaggle-postmortem`. This will offer to convert
LEARNINGS.md "What doesn't work" entries into reusable pattern files.
User reviews and approves before patterns are added here.
```

`patterns/` 子目录初始为空，由 `/kaggle-postmortem` 命令累积。**这是整个插件最大的复利来源**——你打的比赛越多，这个 skill 越聪明。

---

### 5.5 Slash Commands

每个命令是一个 `commands/<name>.md` 文件。Claude Code 会把 markdown 内容当作命令的实现指令。

#### 5.5.1 `kaggle-init.md`

```markdown
---
description: Initialize current directory as a Kaggle autoresearch loop project
---

# /kaggle-init

Set up the current directory for autoresearch on a Kaggle competition.

## Steps

1. Verify current directory is a git repo. If not, run `git init`.
2. Check that the following don't already exist (refuse if they do):
   - CLAUDE.md, COMPETITION.md, GOAL.md, verify.sh
3. Copy templates from `~/.claude/plugins/claude-kaggle-loop/templates/`:
   - CLAUDE.md.tmpl → ./CLAUDE.md
   - COMPETITION.md.tmpl → ./COMPETITION.md
   - GOAL.md.tmpl → ./GOAL.md
   - verify.sh.tmpl → ./verify.sh (chmod +x)
   - train.py.tmpl → ./train.py (only if no train.py exists)
4. Create directories: state/ and .claude/
5. Copy .claude/settings.json template (registers hooks)
6. Touch .claude/kaggle-loop.enabled (activates hooks)
7. Add to .gitignore: state/raw/ and .claude/kaggle-loop.enabled
8. Initial commit: "Initialize claude-kaggle-loop"
9. Print next steps to user:
   - Fill in COMPETITION.md (rules, metric, deadline)
   - Fill in GOAL.md (target metric, verify command)
   - Customize verify.sh for your CV setup
   - Run `/kaggle-start` when ready
```

#### 5.5.2 `kaggle-start.md`

```markdown
---
description: Start the autoresearch loop in the background
---

# /kaggle-start

Start loop.py as a background process.

## Pre-flight checks

1. Confirm CLAUDE.md, COMPETITION.md, GOAL.md, verify.sh, train.py all exist and non-empty
2. Confirm verify.sh is executable
3. Run `bash verify.sh` once on current train.py to establish baseline
   - Parse the METRIC= line. If parsing fails, abort and tell user to fix verify.sh.
4. Confirm ANTHROPIC_API_KEY env var is set
5. If state/attempts.jsonl exists, confirm with user whether to resume or start over

## Launch

1. Append baseline to state/attempts.jsonl as iter=0
2. Initialize state/iter.txt with "0"
3. Initialize state/LEARNINGS.md with template
4. Spawn loop.py as background process:
   `nohup python ~/.claude/plugins/claude-kaggle-loop/runtime/loop.py > state/loop.log 2>&1 &`
5. Save PID to state/loop.pid
6. Print: "Loop started. Use /kaggle-status to monitor, /kaggle-pause to stop."
```

#### 5.5.3 `kaggle-status.md`

````markdown
---
description: Show current loop status with metrics trend
---

# /kaggle-status

Read state/ files and render dashboard.

## Output format

```
=== Autoresearch Loop Status ===
Iteration: 23 / 50
Best metric (CV): 0.8521 (iter 23)
LB: 0.847 (iter 20)
Total cost: $4.32 / $50.00
Total time: 2h 17m

Last 10 iterations:
iter status   metric   delta   summary
20   keep     0.847    +0.001  submitted to LB
21   keep     0.851    +0.004  switched LightGBM dart boosting
22   revert   0.853    -       polynomial features (CV up, holdout down → leakage)
23   keep     0.852    +0.001  target encoding (sklearn, in-CV)
...

Recent learnings:
- 3 entries added to LEARNINGS.md in last consolidation (iter 20)
- 2 anti-patterns identified

Active hypotheses (from LEARNINGS.md "Open questions"):
- Stacking with OOF predictions
- Pseudo-labeling on test set
- CatBoost native categorical handling
```
````

其他 (`kaggle-pause`, `kaggle-resume`, `kaggle-postmortem`) 类似设计，文档里给出完整规约即可。

---

### 5.6 模板文件

#### 5.6.1 `templates/CLAUDE.md.tmpl`

```markdown
# Project Constitution

You are working inside an autoresearch loop on a Kaggle competition.

## Hard rules (NEVER violate)

1. The ONLY file you may modify is `train.py`. All others are read-only.
2. Never modify `verify.sh`, `GOAL.md`, `COMPETITION.md`, anything in `state/` or `data/`.
3. Never run `git push`, `git reset --hard`, `rm -rf`, or `pip install --break-system-packages`.
4. Never submit to Kaggle directly (`kaggle competitions submit ...`). Submissions go through `/kaggle-submit`.
5. Never read test labels. If `data/test_labels.csv` exists, treat it as nonexistent.

## Workflow per iteration

1. Read injected context (current iter, anti-patterns, recent attempts)
2. Read `state/LEARNINGS.md` "What works" and "Open questions" sections
3. Pick ONE focused improvement aligned with the most promising open hypothesis
4. Modify train.py
5. Run `bash verify.sh` and confirm METRIC output is reasonable
6. End your last edit with the AUTORESEARCH-META trailing comment (see autoresearch-loop skill)

## Decision principles

- Prefer one well-reasoned change over multiple speculative changes
- If LEARNINGS.md says "DO NOT RETRY" for an approach, do not retry under any framing
- If you've successfully tried 3+ feature engineering changes in a row, switch category
  (try ensemble, hyperparameters, or model architecture)
- When uncertain between two approaches, pick the one with smaller code change

## Available skills

- `autoresearch-loop` — loop protocol (mandatory read on first iteration)
- `tabular-playbook` — feature engineering, CV strategies, leakage traps (load when relevant)
- `kaggle-ops` — Kaggle API (load when downloading data or checking submissions)
- `error-patterns` — known error patterns library (load when hitting errors)

## Commands

- `bash verify.sh` — run local verification (CV + holdout + guard)
- `bash submit.sh` — DO NOT call directly; use `/kaggle-submit` slash command
```

#### 5.6.2 `templates/COMPETITION.md.tmpl`

```markdown
# Competition: <FILL IN NAME>

URL: <https://www.kaggle.com/competitions/...>

## Type
- [ ] Tabular classification
- [ ] Tabular regression
- [ ] Time series
- [ ] Computer vision
- [ ] NLP
- [ ] Code competition

## Evaluation metric
<e.g., ROC-AUC, RMSE, MAP@5>

Direction: <maximize | minimize>

## Submission format
<paste a few lines of sample_submission.csv>

## Constraints
- Daily submission limit: <5 by default>
- Code competition runtime limit: <if applicable>
- Memory limit: <if applicable>
- External data allowed: <yes/no>
- Pre-trained models allowed: <yes/no>

## Deadline
<UTC date>

## Notes for the agent
<anything competition-specific the agent should know>
```

#### 5.6.3 `templates/verify.sh.tmpl`

```bash
#!/bin/bash
# verify.sh — verifies train.py output across CV, holdout, and guard
# DO NOT MODIFY THIS FILE during the loop. It is the source of truth for metric.
#
# Output format: each metric on its own line, exact format:
#   METRIC <name>=<float>
# Example:
#   METRIC cv=0.8521
#   METRIC cv_holdout=0.8489
#   METRIC guard_pass=1.0

set -e

# 1. Run train.py to produce predictions
python train.py > /dev/null 2>&1

# 2. CV score (your existing CV script — fill in)
CV=$(python -c "from cv import score; print(f'{score():.5f}')")
echo "METRIC cv=$CV"

# 3. Holdout score (use a held-out split the loop never optimizes for)
HOLDOUT=$(python -c "from cv import holdout_score; print(f'{holdout_score():.5f}')")
echo "METRIC cv_holdout=$HOLDOUT"

# 4. Guard: existing tests must still pass (sanity check)
if python -m pytest tests/ -q > /dev/null 2>&1; then
    echo "METRIC guard_pass=1.0"
else
    echo "METRIC guard_pass=0.0"
fi
```

`templates/GOAL.md.tmpl` 和 `templates/train.py.tmpl` 类似简洁，不再展开。

---

## 6. 关键执行流程

### 6.1 用户首次安装到运行

```
1. git clone https://github.com/USER/claude-kaggle-loop ~/claude-kaggle-loop
2. cd ~/claude-kaggle-loop && ./install.sh
   - 复制 skills/ → ~/.claude/skills/
   - 复制 commands/ → ~/.claude/commands/
   - 复制 hooks/ → ~/.claude/hooks/
   - 在 ~/.claude/settings.json 注册 hook（带项目级 enable 开关）
3. cd ~/my-kaggle-comp
4. claude  (启动 Claude Code 交互模式)
5. > /kaggle-init
   - 生成 CLAUDE.md / COMPETITION.md / GOAL.md / verify.sh
   - 创建 state/ 和 .claude/
   - 触发 .claude/kaggle-loop.enabled marker
6. 用户 vim 填写 COMPETITION.md / GOAL.md / verify.sh
7. > /kaggle-start
   - 跑 baseline，写入 state/attempts.jsonl
   - spawn loop.py 后台进程
8. 用户可以关闭 Claude Code，loop.py 在后台继续跑
9. 一段时间后，> /kaggle-status 查看进度
```

### 6.2 loop.py 单轮的完整执行序列

```
[loop.py] check should_continue() → True
    ↓
[loop.py] git commit -m "iter 24 pre" --allow-empty
    ↓
[loop.py] await run_main_agent(24)
    ↓
    [SDK] 起 fresh claude -p with iterate.md prompt
    ↓
    [Claude Code] 自动加载 CLAUDE.md
    ↓
    [Claude Code] hook UserPromptSubmit 触发 → inject-state.sh
        → 注入 LEARNINGS "DO NOT RETRY" + recent 3 attempts
    ↓
    [Claude Code] 按 SKILL.md description 加载 autoresearch-loop skill
    ↓
    [Claude Code] 决定本轮做什么 → 改 train.py
        → hook PreToolUse 触发 → guard-edits.sh 检查
        → Edit 通过（train.py 不在保护列表）
    ↓
    [Claude Code] Bash: bash verify.sh
        → hook PreToolUse → guard-edits.sh
        → 'kaggle competitions submit' 不在命令里，通过
    ↓
    [Claude Code] 看到 METRIC 输出，加 AUTORESEARCH-META 注释
    ↓
    [Claude Code] session 结束（自然 end_turn）
    ↓
[loop.py] 解析 stream-json，提取 metric / approach / summary
    ↓
[loop.py] decide_keep_or_revert()
    - cv 涨 0.0034 ✓
    - cv_holdout 同步涨 ✓
    - guard_pass=1.0 ✓
    → keep
    ↓
[loop.py] git commit -am "iter 24 keep cv=0.8521"
[loop.py] git tag iter-0024
    ↓
[loop.py] append state/attempts.jsonl
[loop.py] update state/iter.txt
[loop.py] save state
    ↓
[loop.py] iter % 10 == 0 ? No (24)
    ↓
回到顶部，iter 25
```

### 6.3 第 30 轮触发 consolidator

```
[loop.py] iter % 10 == 0 ? Yes
    ↓
[loop.py] await run_consolidator()
    ↓
    [SDK] 起 fresh claude -p with consolidator_prompt.md system prompt
    ↓
    [Claude Code] hook UserPromptSubmit → inject-state.sh
        但 consolidator subagent 不在 enabled 项目（or 通过 ENV 区分）→ skip
    ↓
    [Claude Code] 加载受限工具（仅 Read + Edit on LEARNINGS.md）
    ↓
    [Claude Code] 读 attempts.jsonl 最近 10 行
    [Claude Code] 读当前 LEARNINGS.md
    [Claude Code] 按 system prompt 规则更新 LEARNINGS.md
    [Claude Code] 写文件，结束
    ↓
[loop.py] validate_learnings()
    - LEARNINGS.md ≤ 10K chars ✓
    - 所有 [iter N] 引用都存在于 attempts.jsonl ✓
    - 没有 metric 数字硬编码 ✓
    → 通过
    ↓
回到主循环
```

---

## 7. 故障防御清单

按"每条防御对应每个已知故障"组织：

| # | 故障 | 防御机制 | 实现位置 |
|---|---|---|---|
| 1 | LEARNINGS.md 失控膨胀 | 校验 ≤10K chars，超了报警停 | `validate_learnings()` in loop.py |
| 2 | LEARNINGS.md 引用幻觉 iter | 校验所有 `[iter N]` 在 attempts.jsonl 存在 | 同上 |
| 3 | agent 反复试同一失败方向 | hook 注入 "DO NOT RETRY" 区块 | inject-state.sh |
| 4 | agent 改 verify.sh 作弊 | PreToolUse hook 拦截 | guard-edits.sh |
| 5 | 数据泄漏导致 CV 假涨 | holdout + guard 三重验证 | verify.sh.tmpl |
| 6 | session context rot | 每轮 fresh + 30 min 超时 | loop.py SESSION_TIMEOUT_SEC |
| 7 | 成本失控 | 累计 cost 检查 + 终止 | loop.py should_continue |
| 8 | 循环陷局部最优 | 连续 N 轮无改进就终止 | loop.py MAX_NO_IMPROVEMENT_STREAK |
| 9 | 单轮 crash 污染状态 | git checkpoint + revert | loop.py |
| 10 | 误用订阅账号 | install.sh 检测并警告 | install.sh |

---

## 8. 测试策略

### 8.1 单元测试

`tests/` 目录，pytest 跑：

- `test_attempts_schema.py` — attempts.jsonl 写入符合 schema
- `test_metric_parser.py` — verify.sh 输出解析正确
- `test_keep_revert_logic.py` — decide_keep_or_revert() 逻辑覆盖
- `test_validate_learnings.py` — 校验函数能识别幻觉/超长

### 8.2 集成测试

`tests/integration/` 包含一个 **toy 比赛**——很小的 tabular 数据集（比如 sklearn iris 分类），train.py baseline 故意写差一点，期望 loop 能在 5 轮内涨分。

```bash
# tests/integration/run_smoke_test.sh
cd tests/integration/iris_toy
/kaggle-init  # 但模板已经预填好
/kaggle-start
sleep 600     # 等 10 分钟
/kaggle-status
# 校验：iter >= 5, best_metric > baseline
```

这个 smoke test 也是新人理解整个系统的最快路径。

### 8.3 故障注入测试

模拟各种"agent 跑歪了"的情况：

- agent 试图改 verify.sh → 应被 hook 拦截
- agent 输出格式不符 → loop.py 应优雅降级（status="unstructured"）
- verify.sh 返回 NaN → 应触发 revert
- consolidator 写出引用不存在的 iter → 应被 validate_learnings 抓到

---

## 9. 文档结构（README.md 规约）

发布到 GitHub 时，README 必须能让新用户 5 分钟内理解能否用：

```markdown
# claude-kaggle-loop

> Run Claude Code on a Kaggle competition until you wake up to a better leaderboard score.

## What this does
- 一段动图或截图：从 /kaggle-init 到第二天早上看到 metric 上涨

## What this does NOT do
- ❌ Does not auto-rent GPUs
- ❌ Does not auto-submit (you control submissions)
- ❌ Does not work with Claude subscription accounts (API key required)

## Requirements
- Anthropic API key (NOT subscription)
- Claude Code v2.1.111+
- Python 3.10+
- ~/.kaggle/kaggle.json configured

## Quick start
1. `git clone ... && cd claude-kaggle-loop && ./install.sh`
2. `cd your-kaggle-project && claude`
3. `> /kaggle-init`
4. Fill in COMPETITION.md, verify.sh, train.py
5. `> /kaggle-start`
6. Sleep
7. `> /kaggle-status`

## How it works
- 简短架构图（DEVELOPMENT.md 第 3 节那张）
- 一句话："Claude Code's native memory + a thin loop driver + accumulated learnings file"

## Cost expectations
- 一晚上 50 轮 ≈ $5-30 with Sonnet 4.6
- 同样 with Opus 4.7 ≈ $50-200
- Run baseline with Sonnet first

## Safety
- All "spending money" actions (Kaggle submit, GPU rent) require explicit /kaggle-submit
- All file modifications outside train.py are blocked by hooks
- git checkpoint per iteration → any iteration can be reverted

## Limitations and gotchas
（坦诚列出来）
- v0.1 只测试过 tabular，vision/NLP 你自己冒险
- LEARNINGS.md 在 50 轮以上需要人工 review
- Kaggle code competition 还没适配（v0.3 计划）
- Apple Silicon GPU 训练大模型不行（用 Colab/Kaggle Notebook）

## FAQ
（实战 FAQ，不是想象的 FAQ）

## Contributing
- 错误模式 PR 怎么提：复制 patterns/template.md，填好，提 PR
- 比赛 playbook PR 怎么提：在 skills/<comp-type>-playbook/references/ 下加文件

## License
MIT
```

---

## 10. 版本路线图

### v0.1（本版本目标）
- [x] 设计文档（本文件）
- [ ] 主循环 loop.py
- [ ] 5 个核心 slash commands
- [ ] 4 个 skills（autoresearch-loop / kaggle-ops / tabular-playbook / error-patterns 空壳）
- [ ] 2 个 hooks（inject-state / guard-edits）
- [ ] 模板文件
- [ ] integration smoke test (iris toy)
- [ ] README

### v0.2
- [ ] error-patterns 累积更多 pattern（用户测试反馈驱动）
- [ ] 多比赛并行（同一台机器多个 repo 同时跑）
- [ ] dashboard 可视化（HTML 文件，浏览器打开）
- [ ] vision/NLP playbook skill

### v0.3
- [ ] code competition 支持（runtime/memory 约束 skill）
- [ ] compute-options skill（GPU 租赁决策树）
- [ ] 多 agent 实验性支持（manager/worker 拓扑，需另起设计文档）

### v1.0
- [ ] 经验充足后的稳定 release
- [ ] 完整文档站点
- [ ] 累积的 error patterns 分发机制

---

## 11. 实施顺序

按这个顺序，第一周能跑通 v0.1：

| Day | 任务 | 验收标准 |
|---|---|---|
| 1 | 写 `loop.py` + `attempts.jsonl` schema + 一个最小 `verify.sh` 能输出 METRIC 行 | iris smoke test 跑通"循环本身" |
| 2 | 写 `inject-state.sh` + `consolidator_prompt.md` | 经验沉淀被验证写入正确 |
| 3 | 写 4 个 `SKILL.md`（references 留空） | description 触发匹配测试通过 |
| 4 | 写 5 个 slash command + `kaggle-init` 完整流程 | 一行 init 出完整比赛仓库 |
| 5 | 写 `guard-edits.sh` + 故障注入测试 | 10 个故障防御全部生效 |
| 6 | 写真实的 Kaggle tabular 比赛 baseline，跑一晚 50 轮 | metric 单调上升 |
| 7 | 写 README，提 GitHub | 新人能 5 分钟理解 |

---

## 12. 待拍板的设计决策

发布前还有 3 个决策点没定，需要你拍板：

### 决策 A：默认模型用 Sonnet 还是 Opus？

| 选项 | 优势 | 劣势 |
|---|---|---|
| Sonnet 4.6 | 便宜（约 1/5 成本），1M context，足够 tabular | agentic 能力弱于 Opus |
| Opus 4.7 | agentic 能力明显强 | 贵很多，前期探路浪费 |

**建议**：默认 Sonnet，在 `.claude-kaggle/config.yaml` 提供切换；明确写在 README "Cost expectations" 里。

### 决策 B：循环触发方式

| 选项 | 优势 | 劣势 |
|---|---|---|
| `/kaggle-start` 直接 spawn 后台进程 | 用户体验好，一行启动 | 进程管理复杂 |
| 输出"请在另一个终端跑这个命令" | 透明，用户能用 tmux/screen 自己控制 | 多一步操作 |

**建议**：spawn 但把 PID 写入 `state/loop.pid`，提供 `/kaggle-pause` 干净杀进程。

### 决策 C：`error-patterns` 是否随插件分发预置 pattern？

| 选项 | 优势 | 劣势 |
|---|---|---|
| 预置 | 用户首次安装就有几十个 known pattern 可用 | 容易把不准确的 pattern 灌给所有人 |
| 不预置 | 保持插件干净，用户自己积累 | 早期用户体验差 |

**建议**：v0.1 不预置，让 v0.2 通过用户 PR 累积。

---

## 文档使用说明

这份文档是给**实现这个项目的人**（你/合作者/AI agent）看的——任何人读完应该能：

1. 理解系统的每个组件为什么这样设计
2. 知道每个文件该写成什么样
3. 知道遇到边界情况该怎么决策
4. 能从这份文档反推出测试用例

这份文档**不是**给最终用户看的——用户看的是 README.md。两个文档分开维护。

**下一步**：审稿这份文档，特别关注：

1. 第 5 节各组件的设计有没有逻辑漏洞
2. 第 7 节故障防御清单有没有遗漏
3. 第 12 节三个决策怎么拍板
4. 整体范围是否合理（v0.1 是否可在一周内做完）

确认后进入实现阶段——按第 11 节的顺序，先写 `loop.py` 和 `attempts.jsonl` schema。
