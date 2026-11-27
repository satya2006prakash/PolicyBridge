"""
PolicyBridge AI — Embedding and ChromaDB service
Keeps embedding generation behind `EmbeddingProvider` and stores/retrieves chunks
in ChromaDB with persistent storage. Retrieval is ALWAYS filtered by document_id.
"""
import logging
import uuid
from abc import ABC, abstractmethod
from pathlib import Path
from typing import List, Dict, Any, Optional

import httpx

from app.core.config import settings
from app.services.llm_service import LLMNotConfiguredError

logger = logging.getLogger(__name__)

try:
    import chromadb
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False
    logger.warning("ChromaDB not installed.")


COLLECTION_NAME = "policy_chunks"


class EmbeddingProvider(ABC):
    """Abstract embedding provider interface."""

    @abstractmethod
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Embed document chunks for indexing."""

    @abstractmethod
    def embed_query(self, query: str) -> List[float]:
        """Embed a retrieval query."""


class GeminiEmbeddingProvider(EmbeddingProvider):
    """Google Gemini text-embedding REST provider."""

    BASE_URL = "https://generativelanguage.googleapis.com/v1beta"

    def _ensure_configured(self):
        if not settings.llm_configured:
            raise LLMNotConfiguredError(
                "LLM/embedding not configured. Set GEMINI_API_KEY in backend/.env to enable AI features."
            )

    def _embed_single(self, text: str, task_type: str) -> List[float]:
        self._ensure_configured()
        model_name = settings.embedding_model
        if not model_name.startswith("models/"):
            model_name = f"models/{model_name}"

        url = f"{self.BASE_URL}/{model_name}:embedContent"
        response = httpx.post(
            url,
            params={"key": settings.gemini_api_key},
            json={
                "model": model_name,
                "content": {"parts": [{"text": text}]},
                "taskType": task_type,
            },
            timeout=30.0,
        )
        if response.status_code >= 400:
            raise RuntimeError(f"Embedding API error ({response.status_code}): {response.text[:300]}")
        return response.json()["embedding"]["values"]

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return [self._embed_single(t, "RETRIEVAL_DOCUMENT") for t in texts]

    def embed_query(self, query: str) -> List[float]:
        return self._embed_single(query, "RETRIEVAL_QUERY")


_default_embedding_provider: EmbeddingProvider = GeminiEmbeddingProvider()


def get_embedding_provider() -> EmbeddingProvider:
    return _default_embedding_provider


def _get_chroma_client():
    if not CHROMA_AVAILABLE:
        raise RuntimeError("ChromaDB is not installed.")
    Path(settings.chroma_db_path).mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=settings.chroma_db_path)


def _get_collection():
    client = _get_chroma_client()
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def index_chunks(
    document_id: str,
    chunks: List[Dict[str, Any]],
    embedding_provider: Optional[EmbeddingProvider] = None,
) -> List[str]:
    """
    Re-index document chunks in ChromaDB cleanly (deleting any prior chunks for document_id).
    Returns list of ChromaDB vector IDs.
    """
    if not chunks:
        return []

    provider = embedding_provider or get_embedding_provider()
    collection = _get_collection()

    # Ensure re-indexing a document replaces old chunks cleanly
    delete_document_chunks(document_id)

    texts = [c["chunk_text"] for c in chunks]
    embeddings = provider.embed_documents(texts)

    ids: List[str] = []
    metadatas: List[Dict[str, Any]] = []
    for chunk in chunks:
        vec_id = str(uuid.uuid4())
        ids.append(vec_id)
        metadatas.append({
            "document_id": document_id,
            "page_number": int(chunk["page_number"]),
            "chunk_index": int(chunk["chunk_index"]),
            "section_heading": chunk.get("section_heading") or "",
        })

    collection.add(
        ids=ids,
        embeddings=embeddings,
        documents=texts,
        metadatas=metadatas,
    )
    logger.info(f"Indexed {len(chunks)} chunks for document {document_id}")
    return ids


def retrieve_evidence(
    query: str,
    document_id: str,
    n_results: int = 5,
    embedding_provider: Optional[EmbeddingProvider] = None,
) -> List[Dict[str, Any]]:
    """
    Retrieve the most relevant chunks for a query, STRICTLY filtered to the specified document_id.
    Never mixes evidence from different documents.
    """
    collection = _get_collection()

    # Check how many chunks exist for this document to avoid requesting more than exist
    existing = collection.get(where={"document_id": document_id}, include=[])
    doc_chunk_count = len(existing.get("ids") or [])
    if doc_chunk_count == 0:
        return []

    provider = embedding_provider or get_embedding_provider()
    query_embedding = provider.embed_query(query)

    effective_n = min(n_results, doc_chunk_count)
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=effective_n,
        where={"document_id": document_id},
        include=["documents", "metadatas", "distances"],
    )

    chunks: List[Dict[str, Any]] = []
    if results and results.get("documents") and results["documents"][0]:
        for doc, meta, distance in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        ):
            # Defensive double-check that Chroma returned only the requested document
            if meta.get("document_id") != document_id:
                continue
            chunks.append({
                "text": doc,
                "page_number": meta.get("page_number"),
                "section_heading": meta.get("section_heading") or None,
                "relevance_score": max(0.0, 1.0 - float(distance)),
                "document_id": meta.get("document_id"),
            })

    return chunks


def delete_document_chunks(document_id: str) -> None:
    """Remove all indexed chunks for a document from ChromaDB."""
    try:
        collection = _get_collection()
        collection.delete(where={"document_id": document_id})
        logger.info(f"Deleted ChromaDB chunks for document {document_id}")
    except Exception as e:
        logger.error(f"Error deleting chunks for document {document_id}: {e}")
