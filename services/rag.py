from __future__ import annotations

import hashlib
import math
import re
from pathlib import Path
from typing import List

import chromadb

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
CHROMA_DB_PATH = DATA_DIR / "chroma_db"
TRAVEL_DOCS_PATH = DATA_DIR / "travel_docs.txt"
COLLECTION_NAME = "travel_docs_mvp"


class SimpleEmbeddingFunction:
    def __init__(self, dimension: int = 96):
        self.dimension = dimension

    def name(self) -> str:
        return f"simple_hash_embedding_{self.dimension}"

    def __call__(self, input: List[str]) -> List[List[float]]:
        return self.embed_documents(input)

    def embed_documents(self, input):
        if isinstance(input, str):
            input = [input]
        return [self._embed_text(text) for text in input]

    def embed_query(self, input):
        if isinstance(input, str):
            input = [input]
        return [self._embed_text(text) for text in input]

    def _embed_text(self, text: str) -> List[float]:
        vector = [0.0] * self.dimension
        tokens = re.findall(r"[a-z0-9]+", text.lower())
        if not tokens:
            return vector

        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimension
            neighbor = (index + 17) % self.dimension
            vector[index] += 1.0
            vector[neighbor] += 0.35

        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]


def _load_travel_docs() -> List[str]:
    if not TRAVEL_DOCS_PATH.exists():
        return []

    raw_text = TRAVEL_DOCS_PATH.read_text(encoding="utf-8").strip()
    if not raw_text:
        return []

    paragraphs = [chunk.strip() for chunk in re.split(r"\n\s*\n", raw_text) if chunk.strip()]
    if len(paragraphs) <= 1:
        paragraphs = [line.strip() for line in raw_text.splitlines() if line.strip()]
    return paragraphs


def _get_collection():
    client = chromadb.PersistentClient(path=str(CHROMA_DB_PATH))
    embedding_function = SimpleEmbeddingFunction()
    return client.get_or_create_collection(name=COLLECTION_NAME, embedding_function=embedding_function)


def _seed_collection(collection) -> None:
    if collection.count() > 0:
        return

    documents = _load_travel_docs()
    if not documents:
        return

    ids = [f"chunk-{index}" for index in range(len(documents))]
    collection.add(documents=documents, ids=ids)


def get_rag_context(query: str, top_k: int = 3) -> str:
    collection = _get_collection()
    _seed_collection(collection)

    results = collection.query(query_texts=[query], n_results=max(1, top_k))
    documents = results.get("documents", [])
    if not documents:
        return ""

    chunks = [chunk for chunk in documents[0] if chunk.strip()]
    return "\n".join(chunks[:top_k])
