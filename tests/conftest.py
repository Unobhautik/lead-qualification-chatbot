import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["LLM_PROVIDER"] = "none"  # tests never call a paid or remote model

from app.bot import LeadBot  # noqa: E402


@pytest.fixture
def bot():
    return LeadBot(llm=None)


class Chat:
    """Small helper: run a scripted conversation and keep every result."""

    def __init__(self, bot, thread="t"):
        self.bot, self.thread = bot, thread
        self.turns = [bot.start(thread)]

    def say(self, *texts):
        for t in texts:
            self.turns.append(self.bot.chat(self.thread, t))
        return self.turns[-1]

    @property
    def last(self):
        return self.turns[-1]

    def all_text(self):
        return "\n".join(t.reply for t in self.turns)

    def rules(self):
        return {c["rule"].split()[0]: c["passed"] for t in self.turns for c in t.checks}


@pytest.fixture
def chat(bot):
    return lambda thread="t": Chat(bot, thread)
