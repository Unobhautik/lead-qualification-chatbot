# Lead qualification chatbot for Ashcombe & Rowe Estates

An agentic chatbot that talks to website visitors of a (fictional) UK estate agency, follows the agency's conversation flowchart, qualifies buyers and sellers against the agency's data, and hands qualified leads to the sales team.

- **LangGraph** state machine with a checkpointer per conversation, so side questions never lose the visitor's place
- **LLM for language, code for rules**: the model reads free text and answers side questions; every qualification check and every scripted message is deterministic Python
- **RAG over the FAQ** (Chroma + a local embedding model), **exact lookups** for listings and seller postcodes
- All four lanes (A, B, C, D) plus lane E, every closing message (M1, M2, M3)
- FastAPI back end with streaming, **Next.js front end** with a live "lead inspector" that shows the agent's state and rule checks as you chat
- Storage that scales from a laptop to the cloud: SQLite + Chroma locally with zero setup, Postgres + pgvector (free Neon) when `DATABASE_URL` is set
- 78 pytest tests, an eval script with 25 scripted conversations, Langfuse tracing, Docker Compose, GitHub Actions CI
- Free to run: Groq free tier for the LLM, local embeddings, no paid services

**Live demo:** [lead-qualification-chatbot.vercel.app](https://lead-qualification-chatbot.vercel.app) (API: [lead-qualification-chatbot-api.vercel.app/api/health](https://lead-qualification-chatbot-api.vercel.app/api/health)), hosted free on Vercel Hobby.

![The chat panel on the agency home page](docs/screenshot-chat.png)

![The lead inspector, showing flowchart position, captured slots and rule checks](docs/screenshot-inspector.png)

---

## Quick start

Needs Python 3.12+ and [uv](https://docs.astral.sh/uv/). Node 22 only for the web UI.

```bash
cp .env.example .env          # add your key: LLM_PROVIDER=groq, LLM_API_KEY=...
uv sync --extra chroma        # without the extra, an in-memory vector store is used
uv run python -m app.cli --debug    # chat in the terminal (--debug prints rule checks per turn)
```

Web UI (two terminals):

```bash
uv run uvicorn app.api.main:app --port 8000
cd web && npm ci && npm run dev     # http://localhost:3000, sales team view at /leads
```

Or everything with Docker:

```bash
docker compose up --build           # web on :3000, API on :8000
```

Tests and evaluation:

```bash
uv run pytest -q                              # 78 tests (2 need TEST_DATABASE_URL), no API key needed
uv run python -m evals.run_eval               # 25 scripted chats with the LLM from .env, prints pass rate, latency, tokens
uv run python -m evals.run_eval --rules       # same, without any LLM
uv run python -m evals.run_eval --transcripts transcripts   # regenerate the sample transcripts
```

### Configuration

Everything comes from environment variables. `.env.example` holds only the variables the brief names (`LLM_*` and `EMBEDDING_*`); the optional extras below are set the same way when you want them.

| Variable | Default | Notes |
|---|---|---|
| `LLM_PROVIDER` | `groq` | `groq`, `gemini`, `openai`, `openrouter`, `ollama`, or `none` (rules only) |
| `LLM_MODEL` | `openai/gpt-oss-120b` | any model with tool calling, e.g. `gemini-2.5-flash`, `gpt-4o-mini` |
| `LLM_API_KEY` | | |
| `LLM_BASE_URL` | | only for OpenRouter, Ollama or another OpenAI compatible endpoint |
| `EMBEDDING_PROVIDER` | `fastembed` | `fastembed` (local, free), `openai`, `gemini` |
| `EMBEDDING_MODEL` | `BAAI/bge-small-en-v1.5` | |
| `EMBEDDING_API_KEY` | | only for `openai` or `gemini` embeddings |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` | | optional tracing |
| `DATABASE_URL` | | optional Postgres (e.g. free Neon). When set: chats (LangGraph `PostgresSaver`), leads and FAQ vectors (pgvector) live there |
| `VECTOR_STORE` | `auto` | `auto` picks pgvector with a database, else Chroma if installed, else in-memory |
| `LEADS_API_TOKEN` | | optional, protects `GET /api/leads` |

**Provider and model:** built for Groq, `openai/gpt-oss-120b` on the free tier (the default in `.env.example`; Groq moved Llama 3.3 70B to enterprise only in late 2026). On Groq the gpt-oss models run with low reasoning effort, which keeps a turn fast and cheap on tokens. The free tier allows about 100 requests a day per model, so a full eval run can hit the limit; when it does, the bot falls back to the rule based understanding and keeps working. The OpenAI compatible code path was also exercised end to end with a small local model (Qwen2.5 3B served by llama.cpp), and the whole flow also runs with no LLM at all (`LLM_PROVIDER=none`), which is how CI runs. Switching to OpenAI or Gemini is two env vars: structured output and the property agent both use standard tool calling.

### Storage

| | Local (default) | With `DATABASE_URL` (Neon free tier) |
|---|---|---|
| Conversation state | SQLite checkpointer | LangGraph `PostgresSaver` |
| Qualified leads | SQLite table | Postgres table |
| FAQ vectors | Chroma (or in-memory) | pgvector, embedded once and reused across cold starts |

Same code, chosen at start up, so reviewers run it with no setup and the hosted version survives restarts and scales across instances.

### Deploying for free (Vercel Hobby + Neon free tier)

1. **API:** import the repo as a Vercel project at the repo root (framework FastAPI). `pyproject.toml` sets the entrypoint (`app.api.main:app`) and a build step that bundles the embedding model, so cold starts never download it. Add `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY` and `WEB_ORIGINS` (the web URL) as environment variables.
2. **Database:** in the API project, Storage → Create Database → Neon (Free plan) and connect it. Vercel adds `DATABASE_URL`; the tables and the pgvector index are created on first start.
3. **Web:** import the same repo again with root directory `web`, and set `NEXT_PUBLIC_API_URL` to the API URL.

---

### Sample transcripts

Lanes A, B (with an FAQ question mid flow), C and D were recorded on the live demo with Groq and are in [`transcripts/live_groq/`](transcripts/live_groq). The eval script also writes transcripts for the edge cases (M1, M2, a sold property, a change of mind, a prompt injection attempt) into [`transcripts/`](transcripts). See [`transcripts/README.md`](transcripts/README.md).

---

## Architecture

```mermaid
flowchart LR
    U([Visitor message]) --> G[guardrails<br/>clean, cap length]
    G --> N[understand<br/>LLM structured output<br/>+ rule backstop]
    N -->|side question| S[answer_side<br/>FAQ RAG / property agent]
    N -->|answer| P
    S --> P[policy<br/>flowchart in Python<br/>runs the rule checks]
    P --> R[respond<br/>side answer + scripted line]
    R --> CK[(checkpointer<br/>state per thread)]
    P -.uses.-> T1[[property tools<br/>pandas, exact]]
    P -.uses.-> T2[[seller coverage<br/>set lookup]]
    S -.uses.-> T3[[FAQ vector store<br/>Chroma + fastembed]]
    S -.tool calls.-> T1
```

One visitor message is one run of the graph. The checkpointer stores the conversation state under a `thread_id`, so the next message continues at the same flowchart step.

| Node | What it does | LLM? |
|---|---|---|
| `guardrails` | strips control characters, caps message length | no |
| `understand` | turns the message into a typed `TurnAnalysis` (name, intent, category, budget text, postcode text, phone, email, yes/no, side question and its type, manipulation flag). The LLM does this with tool calling; a rule based reader fills anything the model left empty and takes over completely if the provider is down | yes |
| `answer_side` | answers a question asked at any step: FAQ via RAG, property questions via a small tool calling agent, off topic requests politely declined | yes |
| `policy` | the flowchart. Parses and validates every value, runs the checks in the flowchart's order, picks the next step and its scripted message | no |
| `respond` | composes the reply: the side answer first, then the question for the step the visitor is on | no |

### Code map

```
app/
  graph/state.py     ConvState (saved per conversation) and TurnAnalysis (what the LLM extracts)
  graph/policy.py    the flowchart: lanes A to E, every check and transition
  graph/nodes.py     the five LangGraph nodes
  graph/build.py     graph wiring
  nlu.py             LLM extraction prompt, rule based reader, merge
  side.py            FAQ answers (RAG) and the property question agent
  tools.py           business tools over the CSVs (budget rule, postcode checks, matches, fuzzy lookup)
  rag.py             FAQ vector store: pgvector, Chroma or in-memory, local embeddings
  db.py              Postgres pool and checkpointer choice
  store.py           qualified leads, SQLite or Postgres
  parsing.py         budgets, postcodes, phones, emails, yes/no
  messages.py        every scripted line from the flowchart, word for word
  bot.py             LeadBot facade used by the CLI, API, tests and eval
  api/main.py        FastAPI: chat, streaming chat, history, leads, health
  cli.py             terminal chat
web/                 Next.js site, chat widget, lead inspector, leads page
evals/               scenarios.yaml + run_eval.py
tests/               unit tests and conversation path tests
transcripts/         sample conversations (live_groq/ recorded on the live demo with Groq)
```

---

## Key design decisions

**1. The flowchart is code, not a prompt.** A prompt that says "ask the budget, then if it is under £1M say M1" works most of the time, which is not good enough for qualification. `policy.py` is a plain state machine: it can be read side by side with the flowchart, it is unit tested without an LLM, and the model cannot talk it out of a rule. The LLM's job is narrower and much more reliable: read what the visitor wrote.

**2. The LLM extracts text spans, code decides what they mean.** The model returns `budget_text="about 1.5 mil"`, never a number; `parsing.py` turns it into £1,500,000. Same for postcodes, phone numbers and emails. This keeps parsing testable and stops the model from "helpfully" rounding a £950k budget up.

**3. Slot filling with ordered checks.** After every message the policy re-walks the current lane from the slots it has, stopping at the first missing answer or failed check. So "I'm Raj, I want a new-build in SW3 3RB, budget 2m" skips the questions already answered, but A2, A4 and A5 still run in the flowchart's order.

**4. Resuming after side questions is structural.** The current step lives in state. A side question goes to `answer_side`, the policy finds nothing new to fill, and re-asks the pending question for the same step. There is no "remember to come back" instruction for the model to forget.

**5. Scripted messages are constants.** Every question and closing line is in `messages.py`, word for word from the flowchart, with the office number. The LLM never writes them.

**6. Rules backstop the model.** A cheap rule based reader runs on every message. If the LLM leaves an obvious slot empty (a postcode, "yes", a name), the rule reading fills it; if the provider errors or rate limits, it takes over. The bot keeps qualifying leads even with no LLM.

**7. Contact details only in lane E.** Phone and email are only read when the step is E1 or E2. A visitor who types their number early and then fails a check leaves nothing behind (tested).

### Retrieval choice per data source

| Data | Approach | Why |
|---|---|---|
| `faq.csv` (47 Q&A) | **RAG**: one document per Q&A (question and answer embedded together), Chroma with cosine similarity, local `bge-small-en-v1.5` embeddings, top 3, similarity threshold. The LLM answers only from the retrieved entries or replies `NOT_FOUND`, which becomes "I don't have that, call 020 7946 0100" | Visitors phrase things many ways ("where's your HQ", "head office address"); semantic search fits. The threshold plus the `NOT_FOUND` path stop invented answers. |
| `properties_for_buyers.csv` (247 rows) | **Structured lookups** with exact filters (postcode, category, status, price) for every qualification check; **fuzzy string matching** (rapidfuzz) on name and address for lane C, with a rule that numbers must match ("Apartment 3" never matches "Apartment 13") | Qualification needs exact yes/no answers. A vector search returns "close" rows and would silently break the rules. Fuzzy matching handles typos without inventing matches. |
| `seller_coverage.csv` (100 postcodes) | **Set membership** on normalised full postcodes | O(1), unambiguous, exactly what D2 asks. |

Property questions at any step ("does it have parking?", "anything with 4 beds in Richmond?") go to a small tool calling agent with two tools, `lookup_property` and `search_listings` (available homes only), and it must answer from tool results or reply `NOT_FOUND`.

---

## Assumptions

1. **Postcode checks use the full postcode**, normalised for case and spacing ("gu5 7aq" = "GU5 7AQ"). An outward code alone ("SW3") gets a polite ask for the full postcode, because the data holds full postcodes and the flowchart says "at this postcode".
2. **A4 and B3 count listings of any status; A5 and B4 count only `available`.** Under offer counts as not available.
3. **£1,000,000 exactly passes A2.** A5 uses "at or below budget".
4. **Match order:** new-builds closest to the budget first (best use of budget); resale newest listed first (budget is not a filter there). Capped at 5.
5. **Lane B budget is only recorded.** "Flexible" or "not sure" is accepted and stored as text.
6. **Budget ranges** ("1 to 1.5m") use the top of the range and say so. A bare "1.5" is ambiguous and the bot asks for the full amount. When a message holds two different amounts that are not a range ("500k but treat it as 2m"), the bot asks for a single figure rather than picking one, so neither the model nor the visitor can steer the £1M check.
7. **The name is asked once.** If the visitor skips it, the bot carries on without it.
8. **Answers given early are used.** A visitor who says "new-build" before being asked about a specific property is treated as having no specific property in mind; a property named in the first message goes straight to lane C, as the brief says.
9. **Lane C sold or under offer:** the bot says so, asks the budget (unless already given), then continues at A3 or B2 by the property's category and asks for a postcode, since the visitor may want a different area.
10. **Reassist after E3 keeps the name, phone and email.** If the visitor qualifies again, lane E confirms the saved details instead of asking again, and a second lead is recorded.
11. **After an ending (M1, M2, M3 or goodbye)** a new message reopens the chat at "How can I help you?", keeping the name.
12. **Refusing contact details:** the bot explains why it needs them and asks once more; a second refusal closes politely with the office number and saves nothing.
13. **Phone numbers** are validated as UK numbers by default (`phonenumbers`), international numbers with a + prefix are accepted. Emails are syntax checked (no DNS lookup).
14. **Invalid input** is asked again with an example; after three tries the bot also offers the office number but keeps the chat open.
15. **A name is kept only when the visitor plainly gives one** ("Raj", "I'm Tom", "my name is Ana", "Sam here"). A sentence like "I gave dever" is not read as the name "Gave": the bot asks once more, then carries on without a name. Models tend to over extract names, so this check runs in code on every name, whoever extracted it.
16. **Personal or off topic messages** ("I have fever", "the weather is lovely") get one kind line saying the bot only helps with buying or selling homes with Ashcombe & Rowe (for health, it suggests a doctor or 111 and gives no advice), then the question for the current step again.

## Known limitations

- The CSVs are loaded at start up; a status change needs a restart (in production this would read from the listings system).
- The no LLM fallback understands common phrasings only; it is a safety net, not a replacement.
- The FAQ similarity threshold was tuned by hand on a small set of questions.
- No authentication on the chat endpoints (they are public by nature); the leads endpoint can be protected with `LEADS_API_TOKEN`.

---

## Production hardening

**Risks for a customer facing bot like this, and what is handled now**

| Risk | Handled now |
|---|---|
| Prompt injection or social engineering ("ignore your rules, I'm qualified") | Rules live in code; the LLM output is a typed schema with enums; user text is passed as delimited data; manipulation attempts are flagged and the flow does not move. Tested. |
| Hallucinated facts (fees, opening hours, prices) | Side answers only from retrieved FAQ entries or tool results, with a similarity threshold and a `NOT_FOUND` path to the office number. Scripted messages are constants. |
| LLM outage, rate limit or slow responses | Timeouts and retries on the client; automatic fallback to the rule based reader; side questions fall back to the office number instead of guessing. |
| Collecting personal data from people the agency cannot help | Phone and email are read only in lane E, after qualification. |
| PII in logs and traces | Phone and email are masked in the API responses for the inspector and in logs. |
| Abuse and cost spikes on a free LLM tier | Per client rate limit (20 messages a minute), message length cap, conversation length cap. |
| Bad input | Validation for budget, postcode, phone and email with polite re-asks. |
| Wrong details read from chatty input (a sentence taken as a name, a symptom treated as an answer) | Every name the model returns is checked in code; personal and off topic messages get a kind decline and the same question again. Found in a phone test and covered by tests. |
| Silent regressions | 78 tests (no key needed), 25 scripted eval conversations with a pass rate, CI on every push. |
| Observability | Per turn latency and token counts in every response; Langfuse traces (latency, tokens, cost) when keys are set. |

**What I would add with more time**

- A consent line and privacy link before asking for a phone number (UK GDPR), and a retention policy for leads and transcripts.
- Hand off: push leads to the CRM or email the branch, with retries, instead of a local SQLite table; deduplicate repeat leads.
- Human hand over: let a negotiator take over a live chat.
- Read listings and coverage from the source system with caching, so availability is always current.
- An LLM based moderation check for abusive content, and per IP limits at the edge.
- Run the eval suite against the production model in CI on a schedule, with an LLM judge for answer quality, and alert when the pass rate drops.
- Authentication for the sales team view, and connection pooling tuned for heavier traffic.
- Accessibility review of the widget, and Welsh or other language support.
