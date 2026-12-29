.PHONY: install chat api web test eval eval-rules transcripts docker

install:      ## Python deps + web deps
	uv sync --extra chroma && cd web && npm ci
chat:         ## chat in the terminal
	uv run python -m app.cli --debug
api:          ## FastAPI on :8000
	uv run uvicorn app.api.main:app --reload --port 8000
web:          ## Next.js on :3000
	cd web && npm run dev
test:
	uv run pytest -q
eval:         ## scripted conversations with the LLM from .env
	uv run python -m evals.run_eval
eval-rules:   ## same, without any LLM
	uv run python -m evals.run_eval --rules
transcripts:  ## regenerate sample transcripts with the LLM from .env
	uv run python -m evals.run_eval --transcripts transcripts
docker:
	docker compose up --build
