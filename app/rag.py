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
        return LocalFastEmbed(settings.embedding_model, str(settings.storage_dir / "models"))
    if provider == "openai":
        from langchain_openai import OpenAIEmbeddings

        return OpenAIEmbeddings(model=settings.embedding_model or "text-embedding-3-small", api_key=settings.embedding_api_key)
    if provider in ("gemini", "google", "google_genai"):
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        return GoogleGenerativeAIEmbeddings(
            model=settings.embedding_model or "models/gemini-embedding-001", google_api_key=settings.embedding_api_key
        )
    raise ValueError(f"Unknown EMBEDDING_PROVIDER: {settings.embedding_provider}")


class FaqIndex:
    def __init__(self, settings: Settings | None = None):
        from langchain_chroma import Chroma

        self.settings = settings or get_settings()
        faqs = get_dataset().faqs
        fingerprint = hashlib.sha1(
            ("|".join(f"{f.faq_id}{f.question}{f.answer}" for f in faqs) + self.settings.embedding_provider
             + self.settings.embedding_model).encode()
        ).hexdigest()[:12]
        self.store = Chroma(
            collection_name=f"faq_{fingerprint}",
            embedding_function=make_embeddings(self.settings),
            persist_directory=str(self.settings.storage_dir / "chroma"),
            collection_metadata={"hnsw:space": "cosine"},
        )
        if not self.store.get(limit=1)["ids"]:  # build once per data/model version
            docs = [
                Document(
                    page_content=f"Q: {f.question}\nA: {f.answer}",
                    metadata={"faq_id": f.faq_id, "category": f.category, "question": f.question, "answer": f.answer},
                )
                for f in faqs
            ]
            self.store.add_documents(docs, ids=[f.faq_id for f in faqs])
            log.info("built FAQ index with %d entries", len(docs))

    def search(self, query: str, k: int = 3) -> list[FaqHit]:
        results = self.store.similarity_search_with_score(query, k=k)
        hits = []
        for doc, distance in results:  # cosine distance -> similarity
            md = doc.metadata
            hits.append(FaqHit(md["faq_id"], md["question"], md["answer"], round(1.0 - float(distance), 4)))
        return hits

    def relevant(self, query: str, k: int = 3) -> list[FaqHit]:
        return [h for h in self.search(query, k) if h.score >= self.settings.faq_min_score]


@lru_cache
def get_faq_index() -> FaqIndex:
    return FaqIndex()
