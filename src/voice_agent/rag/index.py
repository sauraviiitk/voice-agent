"""Embed the FAQ and price list on this computer and search them by meaning."""

import re
from functools import lru_cache

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import InMemoryVectorStore

from voice_agent import config

MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
FILES = ("faq.md", "price_list.md")


class LocalEmbeddings(Embeddings):
    """Lets LangChain use a fastembed model, which needs no API key."""

    def __init__(self) -> None:
        from fastembed import TextEmbedding  # slow import, only needed for questions

        self.model = TextEmbedding(MODEL_NAME, cache_dir=str(config.MODEL_CACHE))

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self.model.embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


def load_entries() -> list[Document]:
    """One document per '## ID Title' entry."""
    entries = []
    for name in FILES:
        text = (config.DATA_DIR / name).read_text(encoding="utf-8")
        for entry_id, title, body in re.findall(r"^## (\w+) (.+)\n([^#]+)", text, re.MULTILINE):
            entries.append(
                Document(
                    id=entry_id,
                    page_content=f"{title}. {body.strip()}",
                    metadata={"id": entry_id, "file": name},
                )
            )
    return entries


@lru_cache(maxsize=1)
def vector_store() -> InMemoryVectorStore:
    store = InMemoryVectorStore(LocalEmbeddings())
    store.add_documents(load_entries())
    return store


def search(question: str, k: int = 3) -> list[tuple[Document, float]]:
    """The k closest entries with their cosine similarity."""
    return vector_store().similarity_search_with_score(question, k=k)
