from __future__ import annotations
from typing import List, Sequence
import os
import hashlib
from abc import ABC, abstractmethod

from app.core.config import settings
from app.vector_store.cache import EmbeddingCache

import numpy as np


class EmbeddingModel(ABC):
    """Abstract embedding model. Implementations must return a list of vectors (floats).

    Methods must be deterministic for the same inputs and model config.
    """

    @abstractmethod
    def embed_texts(self, texts: Sequence[str]) -> List[List[float]]:
        raise NotImplementedError()


class DeterministicEmbedding(EmbeddingModel):
    """Dependency-light deterministic embedding fallback.

    Produces stable vectors without external model downloads. Useful as a safe
    fallback to prevent API dependency construction failures.
    """

    def __init__(self, dim: int = 128):
        self.dim = dim

    def _embed_one(self, text: str) -> List[float]:
        h = hashlib.sha256((text or "").encode("utf-8")).digest()
        # Repeat digest bytes to fill desired dimension
        vals = []
        while len(vals) < self.dim:
            for b in h:
                vals.append((b / 255.0) * 2.0 - 1.0)
                if len(vals) >= self.dim:
                    break
        return vals

    def embed_texts(self, texts: Sequence[str]) -> List[List[float]]:
        return [self._embed_one(t) for t in texts]


class OpenAIEmbedding(EmbeddingModel):
    def __init__(self, model_name: str | None = None, api_key: str | None = None):
        from openai import OpenAI

        self.model_name = model_name or settings.EMBEDDING_MODEL
        api_key = api_key or settings.OPENAI_API_KEY.get_secret_value()
        self._client = OpenAI(api_key=api_key)
        self._cache = EmbeddingCache()

    def _cache_key(self, text: str) -> str:
        h = hashlib.sha256()
        h.update(self.model_name.encode())
        h.update(text.encode("utf-8"))
        return h.hexdigest()

    def embed_texts(self, texts: Sequence[str]) -> List[List[float]]:
        results = []
        to_fetch = []
        keys = []
        for t in texts:
            k = self._cache_key(t)
            keys.append(k)
            cached = self._cache.get(k)
            if cached is None:
                to_fetch.append(t)
            else:
                results.append(cached)

        # fetch missing
        if to_fetch:
            # OpenAI supports batch embeddings; use v1 client embeddings API
            resp = self._client.embeddings.create(model=self.model_name, input=to_fetch)
            vectors = [r.embedding for r in resp.data]
            # store in cache and in results in order
            fi = 0
            new_cached = []
            for i, k in enumerate(keys):
                if len(results) + len(new_cached) >= len(keys):
                    break
                # if cache miss for this position
                if self._cache.get(k) is None:
                    vec = vectors[fi]
                    fi += 1
                    self._cache.set(k, np.array(vec, dtype=np.float32))
                    new_cached.append(vec)

            # rebuild results preserving order
            results = [self._cache.get(k) for k in keys]

        # convert to plain lists
        return [list(np.asarray(v, dtype=np.float32)) for v in results]


class HFEmbedding(EmbeddingModel):
    def __init__(self, model_name: str | None = None):
        # Use sentence-transformers for embeddings (stable API)
        from sentence_transformers import SentenceTransformer

        self.model_name = model_name or "all-MiniLM-L6-v2"
        self._model = SentenceTransformer(self.model_name)
        self._cache = EmbeddingCache()

    def _cache_key(self, text: str) -> str:
        h = hashlib.sha256()
        h.update(self.model_name.encode())
        h.update(text.encode("utf-8"))
        return h.hexdigest()

    def embed_texts(self, texts: Sequence[str]) -> List[List[float]]:
        import numpy as np

        results = []
        missing = []
        keys = []
        for t in texts:
            k = self._cache_key(t)
            keys.append(k)
            cached = self._cache.get(k)
            if cached is None:
                missing.append(t)
            else:
                results.append(list(np.asarray(cached, dtype=np.float32)))

        if missing:
            vecs = self._model.encode(missing, show_progress_bar=False, convert_to_numpy=True)
            mi = 0
            for i, k in enumerate(keys):
                if self._cache.get(k) is None:
                    v = np.asarray(vecs[mi], dtype=np.float32)
                    mi += 1
                    self._cache.set(k, v)

            results = [self._cache.get(k) for k in keys]

        return [list(np.asarray(v, dtype=np.float32)) for v in results]
