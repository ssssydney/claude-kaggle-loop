#!/usr/bin/env python3
"""
runtime/loop.py — outer driver for claude-kaggle-loop.

Responsibilities:
- spawn fresh Claude Code session per iteration (no --resume; cross-iter knowledge
  flows via state/LEARNINGS.md, not session context)
- git checkpoint before each attempt; keep or revert based on verify.sh metric
- append per-iter row to state/attempts.jsonl
- every CONSOLIDATE_EVERY_N iters spawn a consolidator subagent that distills
  attempts.jsonl into LEARNINGS.md
- enforce termination conditions (max iter / max cost / no-improvement streak / pause flag)

Run: python3 runtime/loop.py  (typically launched via /kaggle-start)
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import signal
import subprocess
import sys
import time
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

# ============================================================
# Configuration (overridable via .claude-kaggle/config.json)
# ============================================================
DEFAULT_CONFIG: dict[str, Any] = {
    "max_iterations": 50,
    "max_cost_usd": 50.0,
    "max_no_improvement_streak": 8,
    "consolidate_every_n": 10,
    "session_timeout_sec": 1800,        # 30 min hard cap per session
    "model": "claude-sonnet-4-6",       # default; switch to opus via config
    "consolidator_model": "claude-sonnet-4-6",
    "metric_higher_is_better": True,    # set False for RMSE / logloss
    "metric_revert_jump": 0.05,         # auto-revert if absolute jump exceeds this (suspicious)
    "primary_metric": "cv",
    "guard_metric": "guard_pass",       # if defined, must equal 1.0 to keep
    "holdout_metric": "cv_holdout",
    "iterate_prompt": "runtime/prompts/iterate.md",
    "consolidator_prompt": "runtime/consolidator_prompt.md",
}

REPO_ROOT = Path.cwd()
PLUGIN_ROOT = Path(__file__).resolve().parent.parent
STATE_DIR = REPO_ROOT / "state"
PAUSE_FLAG = STATE_DIR / "paused.flag"
PID_FILE = STATE_DIR / "loop.pid"
LOG_FILE = STATE_DIR / "loop.log"
ATTEMPTS_FILE = STATE_DIR / "attempts.jsonl"
LEARNINGS_FILE = STATE_DIR / "LEARNINGS.md"
ITER_FILE = STATE_DIR / "iter.txt"
STATE_FILE = STATE_DIR / "loop_state.json"
ENABLE_MARKER = REPO_ROOT / ".claude" / "kaggle-loop.enabled"

# match a line like "METRIC cv=0.8521" or "METRIC cv_holdout=0.8489"
METRIC_RE = re.compile(r"^METRIC\s+([a-zA-Z0-9_]+)\s*=\s*([-+]?[0-9]*\.?[0-9]+(?:[eE][-+]?[0-9]+)?)\s*$")
META_RE = re.compile(
    r"^#\s*AUTORESEARCH-META\s*$\s*^#\s*approach:\s*(?P<approach>.+?)\s*$\s*^#\s*summary:\s*(?P<summary>.+?)\s*$",
    re.MULTILINE,
)

# ============================================================
# Helpers
# ============================================================
def log(msg: str) -> None:
    ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with LOG_FILE.open("a") as f:
            f.write(line + "\n")
    except OSError:
        pass


def run(cmd: list[str] | str, *, check: bool = True, capture: bool = False) -> subprocess.CompletedProcess:
    if isinstance(cmd, str):
        kwargs = {"shell": True}
    else:
        kwargs = {"shell": False}
    return subprocess.run(
        cmd,
        check=check,
        text=True,
        capture_output=capture,
        cwd=REPO_ROOT,
        **kwargs,
    )


def load_config() -> dict[str, Any]:
    cfg = dict(DEFAULT_CONFIG)
    user_cfg = REPO_ROOT / ".claude-kaggle" / "config.json"
    if user_cfg.exists():
        try:
            cfg.update(json.loads(user_cfg.read_text()))
        except json.JSONDecodeError as e:
            log(f"WARN: malformed {user_cfg}: {e}")
    # env-var overrides
    for key in ("model", "max_iterations", "max_cost_usd"):
        env_key = f"KAGGLE_LOOP_{key.upper()}"
        if env_key in os.environ:
            try:
                cfg[key] = type(DEFAULT_CONFIG[key])(os.environ[env_key])
            except (ValueError, TypeError):
                log(f"WARN: ignoring invalid env override {env_key}={os.environ[env_key]}")
    return cfg


# ============================================================
# State
# ============================================================
@dataclass
class LoopState:
    iter: int = 0
    best_metric: float = float("-inf")
    best_iter: int = 0
    no_improvement_streak: int = 0
    total_cost_usd: float = 0.0
    started_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    @classmethod
    def load(cls) -> "LoopState":
        if STATE_FILE.exists():
            try:
                return cls(**json.loads(STATE_FILE.read_text()))
            except (json.JSONDecodeError, TypeError) as e:
                log(f"WARN: state file corrupted ({e}); starting fresh")
        return cls()

    def save(self) -> None:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(json.dumps(asdict(self), indent=2))
        ITER_FILE.write_text(str(self.iter))


@dataclass
class IterMetric:
    primary: Optional[float] = None
    holdout: Optional[float] = None
    guard: Optional[float] = None
    raw: dict[str, float] = field(default_factory=dict)


@dataclass
class AgentResult:
    tokens: dict[str, int] = field(default_factory=lambda: {"input": 0, "output": 0})
    cost_usd: float = 0.0
    duration_sec: float = 0.0
    files_changed: list[str] = field(default_factory=list)
    lines_changed: int = 0
    approach: str = "unstructured"
    summary: str = ""


# ============================================================
# Verify
# ============================================================
def run_verify() -> IterMetric:
    """Execute verify.sh and parse METRIC lines."""
    metric = IterMetric()
    try:
        result = subprocess.run(
            ["bash", "verify.sh"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=900,
        )
    except subprocess.TimeoutExpired:
        log("verify.sh exceeded 15 min — treating as failed run")
        return metric

    output = result.stdout + "\n" + result.stderr
    for line in output.splitlines():
        m = METRIC_RE.match(line.strip())
        if m:
            try:
                metric.raw[m.group(1)] = float(m.group(2))
            except ValueError:
                continue

    cfg = load_config()
    metric.primary = metric.raw.get(cfg["primary_metric"])
    metric.holdout = metric.raw.get(cfg["holdout_metric"])
    metric.guard = metric.raw.get(cfg["guard_metric"])

    if metric.primary is None:
        log(f"verify.sh did not emit METRIC {cfg['primary_metric']}=...")
        log(f"verify.sh full output (last 50 lines):\n" + "\n".join(output.splitlines()[-50:]))
    return metric


# ============================================================
# Decide keep/revert
# ============================================================
def decide_keep_or_revert(metric: IterMetric, state: LoopState, cfg: dict) -> tuple[str, str]:
    """Returns (decision, reason)."""
    if metric.primary is None:
        return "revert", "verify.sh did not emit primary metric"

    # NaN / inf
    if not _is_finite(metric.primary):
        return "revert", f"primary metric not finite: {metric.primary}"

    # guard must pass if configured
    if metric.guard is not None and metric.guard < 1.0:
        return "revert", f"guard failed (got {metric.guard}, need 1.0)"

    # holdout sanity check: if holdout dropped a lot while CV jumped, suspect leakage
    if metric.holdout is not None and state.iter > 0:
        if cfg["metric_higher_is_better"]:
            cv_jump = metric.primary - state.best_metric
            holdout_drop = (state.best_metric - metric.holdout)
            if cv_jump > 0.02 and holdout_drop > 0.02:
                return "revert", f"suspicious cv↑ {cv_jump:+.4f} but holdout↓ {holdout_drop:+.4f} → likely leakage"
        else:
            cv_jump = state.best_metric - metric.primary
            holdout_drop = metric.holdout - state.best_metric
            if cv_jump > 0.02 and holdout_drop > 0.02:
                return "revert", f"suspicious cv improvement but holdout regression → likely leakage"

    # absolute jump too big → suspicious
    if state.iter > 0 and abs(metric.primary - state.best_metric) > cfg["metric_revert_jump"]:
        # only auto-revert if it's an unrealistic IMPROVEMENT (regression is fine, just won't keep)
        improving = (metric.primary > state.best_metric) if cfg["metric_higher_is_better"] else (metric.primary < state.best_metric)
        if improving:
            return "revert", f"unrealistic jump |Δ|={abs(metric.primary - state.best_metric):.4f} > threshold; investigate before keeping"

    # finally — does this beat best?
    is_better = (metric.primary > state.best_metric) if cfg["metric_higher_is_better"] else (metric.primary < state.best_metric)
    if is_better or state.iter == 0:
        return "keep", f"new best (primary={metric.primary:.5f})"
    return "revert", f"no improvement (primary={metric.primary:.5f}, best={state.best_metric:.5f})"


def _is_finite(x: float) -> bool:
    return x == x and x not in (float("inf"), float("-inf"))


# ============================================================
# Parse AUTORESEARCH-META trailing comment in train.py
# ============================================================
def parse_train_meta() -> tuple[str, str]:
    train = REPO_ROOT / "train.py"
    if not train.exists():
        return "unstructured", ""
    text = train.read_text(errors="replace")
    m = META_RE.search(text)
    if not m:
        return "unstructured", ""
    return m.group("approach").strip(), m.group("summary").strip()


def git_files_changed_since(rev: str) -> tuple[list[str], int]:
    try:
        files_out = run(["git", "diff", "--name-only", rev, "HEAD"], capture=True).stdout.strip()
        files = [f for f in files_out.splitlines() if f]
        stat_out = run(["git", "diff", "--shortstat", rev, "HEAD"], capture=True).stdout.strip()
        # "1 file changed, 23 insertions(+), 4 deletions(-)"
        m = re.search(r"(\d+) insertion", stat_out)
        ins = int(m.group(1)) if m else 0
        m = re.search(r"(\d+) deletion", stat_out)
        dele = int(m.group(1)) if m else 0
        return files, ins + dele
    except subprocess.CalledProcessError:
        return [], 0


# ============================================================
# attempts.jsonl
# ============================================================
def log_attempt(
    iter_num: int,
    status: str,
    metric: Optional[IterMetric],
    agent: Optional[AgentResult],
    delta_from_best: Optional[float],
    error: str = "",
) -> None:
    row = {
        "iter": iter_num,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "status": status,
        "metric": {
            "cv": metric.primary if metric else None,
            "cv_holdout": metric.holdout if metric else None,
            "guard_pass": metric.guard if metric else None,
            "lb": None,
            "raw": metric.raw if metric else {},
        },
        "delta_from_best": delta_from_best,
        "approach": agent.approach if agent else "unknown",
        "files_changed": agent.files_changed if agent else [],
        "lines_changed": agent.lines_changed if agent else 0,
        "duration_sec": agent.duration_sec if agent else 0.0,
        "tokens": agent.tokens if agent else {"input": 0, "output": 0},
        "cost_usd": agent.cost_usd if agent else 0.0,
        "summary_one_line": agent.summary if agent else "",
        "error": error,
    }
    ATTEMPTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with ATTEMPTS_FILE.open("a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


# ============================================================
# Termination
# ============================================================
def should_continue(state: LoopState, cfg: dict) -> bool:
    if state.iter >= cfg["max_iterations"]:
        log(f"STOP: reached max_iterations ({cfg['max_iterations']})")
        return False
    if state.total_cost_usd >= cfg["max_cost_usd"]:
        log(f"STOP: cost ${state.total_cost_usd:.2f} ≥ cap ${cfg['max_cost_usd']:.2f}")
        return False
    if state.no_improvement_streak >= cfg["max_no_improvement_streak"]:
        log(f"STOP: no improvement for {state.no_improvement_streak} iters in a row")
        return False
    if PAUSE_FLAG.exists():
        log("STOP: state/paused.flag detected (set by /kaggle-pause)")
        return False
    return True


def termination_reason(state: LoopState, cfg: dict) -> str:
    if PAUSE_FLAG.exists():
        return "user_paused"
    if state.iter >= cfg["max_iterations"]:
        return "max_iterations"
    if state.total_cost_usd >= cfg["max_cost_usd"]:
        return "cost_cap"
    if state.no_improvement_streak >= cfg["max_no_improvement_streak"]:
        return "no_improvement_streak"
    return "unknown"


# ============================================================
# Main agent invocation (Claude Agent SDK)
# ============================================================
async def run_main_agent(iter_num: int, state: LoopState, cfg: dict) -> AgentResult:
    """Spawn fresh Claude Code session for one iteration."""
    try:
        from claude_agent_sdk import query, ClaudeAgentOptions
    except ImportError as e:
        raise RuntimeError(
            "claude-agent-sdk not installed. Run `pip install claude-agent-sdk`."
        ) from e

    iterate_prompt = (PLUGIN_ROOT / cfg["iterate_prompt"]).read_text()
    system_prompt = iterate_prompt.replace("{ITER}", str(iter_num))

    options = ClaudeAgentOptions(
        allowed_tools=["Read", "Edit", "Bash", "Grep", "Glob"],
        disallowed_tools=["Write"],
        permission_mode="acceptEdits",
        model=cfg["model"],
        system_prompt=system_prompt,
        cwd=str(REPO_ROOT),
    )

    task = (
        f"This is iteration {iter_num} of an autoresearch loop. "
        f"Make ONE focused improvement to train.py and verify it with `bash verify.sh`. "
        f"End your last edit to train.py with the AUTORESEARCH-META trailing comment "
        f"(see autoresearch-loop skill). Do not modify any file other than train.py."
    )

    result = AgentResult()
    start = time.time()

    async for msg in query(prompt=task, options=options):
        if time.time() - start > cfg["session_timeout_sec"]:
            raise TimeoutError(f"session exceeded {cfg['session_timeout_sec']}s")
        # Pull final usage/cost out of the terminal "result" message
        msg_type = getattr(msg, "type", None) or msg.__class__.__name__.lower()
        if msg_type in ("result", "resultmessage"):
            usage = getattr(msg, "usage", None) or getattr(msg, "tokens", {}) or {}
            if isinstance(usage, dict):
                result.tokens = {
                    "input": usage.get("input_tokens", usage.get("input", 0)),
                    "output": usage.get("output_tokens", usage.get("output", 0)),
                }
            cost = getattr(msg, "total_cost_usd", None) or getattr(msg, "cost_usd", 0.0)
            try:
                result.cost_usd = float(cost) if cost else 0.0
            except (TypeError, ValueError):
                result.cost_usd = 0.0

    result.duration_sec = time.time() - start
    return result


# ============================================================
# Consolidator
# ============================================================
async def run_consolidator(cfg: dict) -> None:
    """Distill recent attempts.jsonl into LEARNINGS.md (separate, restricted-tool subagent)."""
    try:
        from claude_agent_sdk import query, ClaudeAgentOptions
    except ImportError:
        log("WARN: claude_agent_sdk not available, skipping consolidation")
        return

    sys_prompt = (PLUGIN_ROOT / cfg["consolidator_prompt"]).read_text()
    options = ClaudeAgentOptions(
        allowed_tools=["Read", "Edit"],
        permission_mode="acceptEdits",
        model=cfg["consolidator_model"],
        system_prompt=sys_prompt,
        cwd=str(REPO_ROOT),
    )
    prompt = (
        "Read the last 15 lines of state/attempts.jsonl and the current state/LEARNINGS.md. "
        "Update state/LEARNINGS.md following the rules in your system prompt. "
        "Touch no other file. Output nothing."
    )
    log("Consolidator started")
    async for _ in query(prompt=prompt, options=options):
        pass
    log("Consolidator finished")
    validate_learnings()


def validate_learnings() -> None:
    """Quality gate: size cap, iter-ref must point to existing attempts."""
    if not LEARNINGS_FILE.exists():
        return
    text = LEARNINGS_FILE.read_text()
    if len(text) > 12000:
        log(f"WARN: LEARNINGS.md is {len(text)} chars (cap 10K + 20% slack); needs compression")
    valid_iters: set[int] = set()
    if ATTEMPTS_FILE.exists():
        for line in ATTEMPTS_FILE.read_text().splitlines():
            try:
                valid_iters.add(int(json.loads(line).get("iter", -1)))
            except (json.JSONDecodeError, ValueError):
                continue
    refd = {int(m) for m in re.findall(r"\[iter\s+(\d+)", text)}
    bogus = refd - valid_iters
    if bogus:
        log(f"WARN: LEARNINGS.md references non-existent iters: {sorted(bogus)}")


# ============================================================
# Main loop
# ============================================================
async def main() -> int:
    cfg = load_config()

    if not ENABLE_MARKER.exists():
        log(f"FATAL: {ENABLE_MARKER} not found. Run /kaggle-init first.")
        return 2

    if not (REPO_ROOT / "verify.sh").exists():
        log("FATAL: verify.sh missing. Run /kaggle-init first.")
        return 2

    PID_FILE.parent.mkdir(parents=True, exist_ok=True)
    PID_FILE.write_text(str(os.getpid()))

    # graceful shutdown on SIGTERM (set by /kaggle-pause)
    def _on_sigterm(*_):
        log("SIGTERM received → writing pause flag and exiting")
        PAUSE_FLAG.touch()
        sys.exit(0)
    signal.signal(signal.SIGTERM, _on_sigterm)

    state = LoopState.load()
    log(f"Loop start | iter={state.iter} best={state.best_metric:.5f} cost=${state.total_cost_usd:.2f}")
    log(f"Config: model={cfg['model']} max_iter={cfg['max_iterations']} cost_cap=${cfg['max_cost_usd']}")

    while should_continue(state, cfg):
        iter_num = state.iter + 1
        log(f"=== Iteration {iter_num} ===")

        # 1. checkpoint pre
        try:
            run(["git", "add", "-A"])
            run(["git", "commit", "-m", f"iter {iter_num} pre", "--allow-empty"], check=False)
            pre_rev = run(["git", "rev-parse", "HEAD"], capture=True).stdout.strip()
        except subprocess.CalledProcessError as e:
            log(f"git checkpoint failed: {e}")
            break

        # 2. invoke main agent
        agent: Optional[AgentResult] = None
        try:
            agent = await run_main_agent(iter_num, state, cfg)
        except TimeoutError as e:
            log(f"TIMEOUT: {e}")
            run(["git", "reset", "--hard", pre_rev])
            log_attempt(iter_num, "timeout", None, None, None, error=str(e))
            state.iter = iter_num
            state.no_improvement_streak += 1
            state.save()
            continue
        except KeyboardInterrupt:
            log("Interrupted by user (Ctrl-C)")
            return 130
        except Exception as e:
            log(f"CRASH: {type(e).__name__}: {e}")
            run(["git", "reset", "--hard", pre_rev])
            log_attempt(iter_num, "crash", None, None, None, error=f"{type(e).__name__}: {e}")
            state.iter = iter_num
            state.no_improvement_streak += 1
            state.save()
            continue

        # 3. read meta + diff stats
        approach, summary = parse_train_meta()
        agent.approach = approach
        agent.summary = summary
        files, lines = git_files_changed_since(pre_rev)
        agent.files_changed = files
        agent.lines_changed = lines

        if not files:
            log("Agent made no file changes — counting as no-op iter")
            log_attempt(iter_num, "no_op", None, agent, None)
            state.iter = iter_num
            state.no_improvement_streak += 1
            state.save()
            continue

        # 4. verify
        metric = run_verify()

        # 5. decide
        decision, reason = decide_keep_or_revert(metric, state, cfg)
        log(f"Decision: {decision} ({reason})")

        delta = None
        if decision == "keep":
            run(["git", "add", "-A"])
            tag = f"iter-{iter_num:04d}"
            run(["git", "commit", "-m", f"iter {iter_num} keep cv={metric.primary:.5f}"], check=False)
            run(["git", "tag", "-f", tag])
            if metric.primary is not None:
                if state.iter == 0 or (cfg["metric_higher_is_better"] and metric.primary > state.best_metric) or (not cfg["metric_higher_is_better"] and metric.primary < state.best_metric):
                    delta = metric.primary - state.best_metric if state.iter > 0 else 0.0
                    state.best_metric = metric.primary
                    state.best_iter = iter_num
                    state.no_improvement_streak = 0
                else:
                    state.no_improvement_streak += 1
        else:
            run(["git", "reset", "--hard", pre_rev])
            state.no_improvement_streak += 1

        log_attempt(iter_num, decision, metric, agent, delta, error=reason if decision == "revert" else "")
        state.iter = iter_num
        state.total_cost_usd += agent.cost_usd
        state.save()

        # 6. periodic consolidation
        if iter_num % cfg["consolidate_every_n"] == 0:
            try:
                await run_consolidator(cfg)
            except Exception as e:
                log(f"WARN: consolidator failed: {e}")

    log(f"Loop ended. Reason: {termination_reason(state, cfg)}")
    log(f"Final: iter={state.iter} best={state.best_metric:.5f} (iter {state.best_iter}) cost=${state.total_cost_usd:.2f}")
    try:
        PID_FILE.unlink()
    except FileNotFoundError:
        pass
    return 0


if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(main()))
    except KeyboardInterrupt:
        sys.exit(130)
