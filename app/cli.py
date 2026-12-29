"""Chat with the bot in the terminal:  uv run python -m app.cli  (add --debug to see each rule check)."""
from __future__ import annotations

import argparse
import logging
import uuid

from app.bot import LeadBot
from app.config import get_settings
from app.llm import get_llm, llm_enabled


def main() -> None:
    ap = argparse.ArgumentParser(description="Ashcombe & Rowe lead qualification chatbot")
    ap.add_argument("--debug", action="store_true", help="show step, rule checks and metrics after each reply")
    args = ap.parse_args()
    logging.basicConfig(level=logging.WARNING)
    s = get_settings()
    mode = f"{s.llm_provider} / {s.llm_model}" if llm_enabled() else "rules only (no LLM configured)"
    print(f"[model: {mode}]  type 'quit' to exit\n")
    bot = LeadBot(llm=get_llm())
    thread = uuid.uuid4().hex
    print("Bot:", bot.start(thread).reply)
    while True:
        try:
            text = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if text.lower() in ("quit", "exit"):
            break
        r = bot.chat(thread, text)
        print("\nBot:", r.reply)
        if r.quick_replies:
            print("     [" + " | ".join(r.quick_replies) + "]")
        if args.debug:
            for c in r.checks:
                print(f"     {'PASS' if c['passed'] else 'FAIL'} {c['rule']} ({c['detail']})")
            m = r.metrics
            print(f"     step={r.step} nlu={m.get('nlu')} latency={m.get('latency_ms')}ms tokens={m.get('tokens', {}).get('total')}")
        if r.ended:
            print("\n[conversation ended; type again to start over]")


if __name__ == "__main__":
    main()
