"""Runs scripted conversations through the real bot and reports a pass rate.

    uv run python -m evals.run_eval                      # uses the LLM from .env
    uv run python -m evals.run_eval --rules              # no LLM (rule based understanding only)
    uv run python -m evals.run_eval --transcripts transcripts/   # also writes markdown transcripts
"""
from __future__ import annotations

import argparse
import re
import statistics
import sys
import time
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def check(sc: dict, results: list, state: dict) -> list[str]:
    exp, last = sc.get("expect", {}), results[-1]
    fails = []
    replies = [r.reply for r in results]
    rules = {c["rule"].split()[0]: c["passed"] for r in results for c in r.checks}
    if "step" in exp and last.step != exp["step"]:
        fails.append(f"step {last.step} != {exp['step']}")
    if "ended" in exp and bool(state.get("ended")) != exp["ended"]:
        fails.append(f"ended {state.get('ended')} != {exp['ended']}")
    if "outcome" in exp:
        got = "qualified" if state.get("leads") and exp["outcome"] == "qualified" else state.get("outcome")
        if got != exp["outcome"]:
            fails.append(f"outcome {got} != {exp['outcome']}")
    if "journey" in exp:
        journeys = [ld["journey"] for ld in state.get("leads") or []] + [state.get("journey")]
        if exp["journey"] not in journeys and state.get("lane") != exp["journey"]:
            fails.append(f"journey {journeys} missing {exp['journey']}")
    for k, v in (exp.get("rules") or {}).items():
        if rules.get(k) is not v:
            fails.append(f"rule {k} {rules.get(k)} != {v}")
    for s in exp.get("reply_contains", []):
        if s not in last.reply:
            fails.append(f"final reply lacks '{s}'")
    for s in exp.get("any_contains", []):
        if not any(s in r for r in replies):
            fails.append(f"no reply contains '{s}'")
    for s in exp.get("none_contains", []):
        if any(s in r for r in replies):
            fails.append(f"a reply contains '{s}'")
    if exp.get("phone_captured") is False and state.get("phone"):
        fails.append("phone captured from an unqualified visitor")
    return fails


def write_transcript(path: Path, sc: dict, bot, thread: str, model: str) -> None:
    title = sc["transcript"].replace("_", " ")
    title = re.sub(r"\blane (\w)\b", lambda m: f"lane {m.group(1).upper()}", title)
    title = title[0].upper() + title[1:]
    lines = [f"# {title}", "", f"Model: `{model}` · generated {date.today().isoformat()} by `evals/run_eval.py`", ""]
    for m in bot.history(thread):
        who = "**Visitor:**" if m["role"] == "user" else "**Bot:**"
        lines.append(f"{who} {m['text']}".replace("\n", "  \n"))
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rules", action="store_true", help="run without an LLM")
    ap.add_argument("--only", help="run scenarios whose name contains this")
    ap.add_argument("--transcripts", type=Path, help="write markdown transcripts to this folder")
    args = ap.parse_args()

    import os

    if args.rules:
        os.environ["LLM_PROVIDER"] = "none"
    from app.bot import LeadBot
    from app.config import get_settings
    from app.llm import get_llm, llm_enabled

    s = get_settings()
    model = f"{s.llm_provider} / {s.llm_model}" if llm_enabled() else "rules only (no LLM)"
    bot = LeadBot(llm=get_llm())
    scenarios = yaml.safe_load((ROOT / "evals" / "scenarios.yaml").read_text())
    if args.only:
        scenarios = [sc for sc in scenarios if args.only in sc["name"]]
    if args.transcripts:
        args.transcripts.mkdir(parents=True, exist_ok=True)

    print(f"Model: {model}\n")
    passed, latencies, tokens = 0, [], []
    for i, sc in enumerate(scenarios):
        thread = f"eval-{i}-{int(time.time())}"
        bot.start(thread)
        results = []
        for turn in sc["turns"]:
            r = bot.chat(thread, turn)
            results.append(r)
            latencies.append(r.metrics.get("latency_ms", 0))
            tokens.append(r.metrics.get("tokens", {}).get("total", 0))
        fails = check(sc, results, bot.state(thread))
        ok = not fails
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'}  {sc['name']}" + ("" if ok else "\n      " + "\n      ".join(fails)))
        if args.transcripts and sc.get("transcript"):
            write_transcript(args.transcripts / f"{sc['transcript']}.md", sc, bot, thread, model)

    n = len(scenarios)
    print(f"\nPass rate: {passed}/{n} ({100 * passed / n:.0f}%)")
    if latencies:
        print(f"Per turn latency: median {statistics.median(latencies):.0f} ms, p95 {sorted(latencies)[int(len(latencies) * 0.95) - 1]:.0f} ms")
        print(f"Tokens: {sum(tokens)} total, {statistics.mean(tokens):.0f} per turn")
    return 0 if passed == n else 1


if __name__ == "__main__":
    raise SystemExit(main())
