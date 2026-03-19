from __future__ import annotations
from typing import List, Optional, Dict, Any
from app.vector_store.service import VectorStoreService
from app.vector_store.embeddings import EmbeddingModel
from app.ingest.store import IngestionStore
from app.core.logger import logger
from app.core.config import settings


class Retriever:
    """Retriever that uses a VectorStoreService and an EmbeddingModel to return
    top-k chunks with similarity scores and metadata. Provides a fallback when
    no relevant context is found.
    """

    def __init__(self, vector_service: VectorStoreService, embedding_model: EmbeddingModel, store: IngestionStore | None = None):
        self.vector_service = vector_service
        self.embedding_model = embedding_model
        self.store = store or IngestionStore()

    def retrieve(self, query: str, top_k: Optional[int] = None, similarity_cutoff: Optional[float] = None) -> List[Dict[str, Any]]:
        """Return list of results with fields: `text`, `url`, `chunk_index`, `score`, `similarity`.

        - `score` is the raw distance returned by FAISS (L2). Lower is better.
        - `similarity` is a normalized 0..1 score computed as `1 / (1 + dist)` for convenience.
        - If no results are found or all scores are invalid, returns a single fallback entry with `fallback: True`.
        """
        try:
            results = self.vector_service.search(query, self.embedding_model, top_k=top_k)
        except Exception as exc:
            logger.exception("Vector search failed: %s", exc)
            return [{"fallback": True, "message": "Vector search failed", "error": str(exc)}]

        if not results:
            return [{"fallback": True, "message": "No relevant context found"}]

        out: List[Dict[str, Any]] = []
        for r in results:
            try:
                url = r.get("url")
                chunk_index = int(r.get("chunk_index")) if r.get("chunk_index") is not None else None
                score = r.get("score")
                if score is None:
                    continue
                # compute a simple similarity measure
                try:
                    similarity = 1.0 / (1.0 + float(score))
                except Exception:
                    similarity = None

                text = None
                if url is not None and chunk_index is not None:
                    text = self.store.get_document(url, chunk_index)

                out.append({
                    "text": text,
                    "url": url,
                    "chunk_index": chunk_index,
                    "score": float(score),
                    "similarity": similarity,
                    "fallback": False,
                })
            except Exception as exc:
                logger.exception("Failed assembling result entry: %s", exc)
                continue

        # optionally apply cutoff
        if similarity_cutoff is not None:
            filtered = [o for o in out if o.get("similarity") is not None and o["similarity"] >= similarity_cutoff]
            if not filtered:
                return [{"fallback": True, "message": "No relevant context above similarity cutoff"}]
            return filtered

        if not out:
            return [{"fallback": True, "message": "No retrievable context available"}]

        return out
