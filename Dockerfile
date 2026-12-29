# API image: FastAPI + LangGraph bot. The local embedding model is downloaded at build time.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
RUN pip install --no-cache-dir uv==0.9.*
WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --extra chroma --no-install-project

COPY app ./app
COPY data ./data
# build the FAQ vector index (and fetch the embedding model) once, at image build
RUN LLM_PROVIDER=none uv run --no-dev python -c "from app.rag import get_faq_index; get_faq_index()"

RUN useradd --create-home bot && chown -R bot /app
USER bot
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')"
CMD ["uv", "run", "--no-dev", "uvicorn", "app.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
