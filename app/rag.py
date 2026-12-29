"""FAQ retrieval: RAG over faq.csv with a Chroma vector store.

One document per Q&A pair (question + answer embedded together, so a visitor's
wording can match either). Cosine similarity with a threshold: below it we say
we don't know rather than guess.
"""
from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from functools import lru_cache

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from app.config import Settings, get_settings
from app.data import get_dataset

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class FaqHit:
    faq_id: str
    question: str
    answer: str
    score: float


class LocalFastEmbed(Embeddings):
    """Local ONNX embedding model via fastembed: free, no API key, no torch."""

    def __init__(self, model_name: str, cache_dir: str):
        from fastembed import TextEmbedding

        self.model = TextEmbedding(model_name=model_name, cache_dir=cache_dir)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [v.tolist() for v in self.model.embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        return next(iter(self.model.query_embed(text))).tolist()


def make_embeddings(settings: Settings) -> Embeddings:
    provider = settings.embedding_provider.lower()
    if provider == "fastembed":
        return LocalFastEmbed(settings.embedding_model, str(settings.model_dir))
    if provider == "openai":
        from langchain_openai import OpenAIEmbeddings

        return OpenAIEmbeddings(model=settings.embedding_model or "text-embedding-3-small", api_key=settings.embedding_api_key)
    if provider in ("gemini", "google", "google_genai"):
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        return GoogleGenerativeAIEmbeddings(
            model=settings.embedding_model or "models/gemini-embedding-001", google_api_key=settings.embedding_api_key
        )
    raise ValueError(f"Unknown EMBEDDING_PROVIDER: {settings.embedding_provider}")


def _fingerprint(settings: Settings) -> str:
    faqs = get_dataset().faqs
    return hashlib.sha1(
        ("|".join(f"{f.faq_id}{f.question}{f.answer}" for f in faqs) + settings.embedding_provider
         + settings.embedding_model).encode()
    ).hexdigest()[:12]


def _doc_text(f) -> str:
    return f"Q: {f.question}\nA: {f.answer}"


class FaqIndex:
    """FAQ vector store. Backends: pgvector (Postgres, used when DATABASE_URL is set),
    Chroma (local default) or an in-memory store (fallback when Chroma is not installed)."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.embeddings = make_embeddings(self.settings)
        self.fingerprint = _fingerprint(self.settings)
        choice = self.settings.vector_store.lower()
        if choice == "auto":
            choice = "pgvector" if self.settings.database_url else ("chroma" if _has_chroma() else "memory")
        self.backend = choice
        if choice == "pgvector":
            self._init_pgvector()
        elif choice == "chroma":
            self._init_chroma()
        else:
            self._init_memory()
        log.info("FAQ index ready (%s)", self.backend)

    # --- Chroma (local) ---
    def _init_chroma(self) -> None:
        from langchain_chroma import Chroma

        self.store = Chroma(
            collection_name=f"faq_{self.fingerprint}",
            embedding_function=self.embeddings,
            persist_directory=str(self.settings.storage_dir / "chroma"),
            collection_metadata={"hnsw:space": "cosine"},
        )
        if not self.store.get(limit=1)["ids"]:  # build once per data/model version
            faqs = get_dataset().faqs
            self.store.add_documents([self._doc(f) for f in faqs], ids=[f.faq_id for f in faqs])

    # --- in memory ---
    def _init_memory(self) -> None:
        from langchain_core.vectorstores import InMemoryVectorStore

        self.store = InMemoryVectorStore(self.embeddings)
        faqs = get_dataset().faqs
        self.store.add_documents([self._doc(f) for f in faqs], ids=[f.faq_id for f in faqs])

    @staticmethod
    def _doc(f) -> Document:
        return Document(
            page_content=_doc_text(f),
            metadata={"faq_id": f.faq_id, "category": f.category, "question": f.question, "answer": f.answer},
        )

    # --- pgvector (Postgres, e.g. Neon) ---
    def _init_pgvector(self) -> None:
        from app.db import get_pool

        self.pool = get_pool()
        faqs = get_dataset().faqs
        with self.pool.connection() as conn:
            conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
            dim = len(self.embeddings.embed_query("dimension check"))
            conn.execute(
                f"""CREATE TABLE IF NOT EXISTS faq_vectors (
                    faq_id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, category TEXT, question TEXT,
                    answer TEXT, embedding vector({dim}) NOT NULL)"""
            )
            current = conn.execute(
                "SELECT count(*) FROM faq_vectors WHERE fingerprint = %s", (self.fingerprint,)
            ).fetchone()[0]
            if current != len(faqs):  # first run or the FAQ / model changed: re-embed once
                vectors = self.embeddings.embed_documents([_doc_text(f) for f in faqs])
                with conn.transaction():
                    conn.execute("DELETE FROM faq_vectors")
                    for f, v in zip(faqs, vectors):
                        conn.execute(
                            "INSERT INTO faq_vectors VALUES (%s,%s,%s,%s,%s,%s::vector)",
                            (f.faq_id, self.fingerprint, f.category, f.question, f.answer, _vec(v)),
                        )

    def search(self, query: str, k: int = 3) -> list[FaqHit]:
        if self.backend == "pgvector":
            q = _vec(self.embeddings.embed_query(query))
            with self.pool.connection() as conn:
                rows = conn.execute(
                    """SELECT faq_id, question, answer, 1 - (embedding <=> %s::vector) AS score
                       FROM faq_vectors ORDER BY embedding <=> %s::vector LIMIT %s""",
                    (q, q, k),
                ).fetchall()
            return [FaqHit(r[0], r[1], r[2], round(float(r[3]), 4)) for r in rows]
        if self.backend == "chroma":
            results = [(d, 1.0 - float(dist)) for d, dist in self.store.similarity_search_with_score(query, k=k)]
        else:
            results = [(d, float(sc)) for d, sc in self.store.similarity_search_with_score(query, k=k)]
        return [FaqHit(d.metadata["faq_id"], d.metadata["question"], d.metadata["answer"], round(sc, 4))
                for d, sc in results]

    def relevant(self, query: str, k: int = 3) -> list[FaqHit]:
        return [h for h in self.search(query, k) if h.score >= self.settings.faq_min_score]


def _vec(v) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in v) + "]"


def _has_chroma() -> bool:
    try:
        import langchain_chroma  # noqa: F401

        return True
    except ImportError:
        return False


@lru_cache
def get_faq_index() -> FaqIndex:
    return FaqIndex()
