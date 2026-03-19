from __future__ import annotations
from typing import Iterable, List, Optional, Dict, Any
from pathlib import Path
import sqlite3
import json
import numpy as np
import faiss

from app.core.config import settings
from app.vector_store.embeddings import EmbeddingModel
from app.vector_store.cache import EmbeddingCache
from app.core.logger import logger


class VectorStoreService:
    """FAISS-backed vector store with metadata persisted to SQLite.

    - Supports save/load of index
    - Incremental updates
    - Uses an EmbeddingModel to compute embeddings and an EmbeddingCache to reuse them
    """

    def __init__(self, dim: Optional[int] = None, index_path: Path | None = None, db_path: Path | None = None):
        self.index_path = Path(index_path) if index_path else settings.VECTOR_DB_DIR / "faiss.index"
        self.db_path = Path(db_path) if db_path else settings.VECTOR_DB_DIR / "vectors.db"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._ensure_tables()
        self._cache = EmbeddingCache()
        # lazy init index
        self._index: Optional[faiss.IndexIDMap] = None
        self._dim = dim

    def _ensure_tables(self):
        cur = self._conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS metadata (
                id INTEGER PRIMARY KEY,
                uid TEXT UNIQUE,
                url TEXT,
                chunk_index INTEGER,
                meta_json TEXT
            )
            """
        )
        self._conn.commit()

    def _init_index(self, dim: int):
        if self._index is not None:
            # If dimension changed (e.g. switched embedding model), rebuild from scratch
            existing_dim = self._index.d
            if existing_dim != dim:
                print(f"[VECTOR] Dimension mismatch: index has dim={existing_dim}, new vectors dim={dim}. Rebuilding index + clearing metadata.")
                self._index = None
                self._dim = None
                # Clear stale metadata so old IDs don't pollute new index
                try:
                    self._conn.execute("DELETE FROM metadata")
                    self._conn.commit()
                except Exception:
                    pass
            else:
                return
        quant = faiss.IndexFlatL2(dim)
        self._index = faiss.IndexIDMap(quant)
        self._dim = dim

    def add_documents(self, url: str, texts: Iterable[str], embedding_model: EmbeddingModel) -> List[int]:
        """Compute embeddings (with caching) and add vectors to FAISS, storing metadata.

        Returns list of internal ids assigned to vectors.
        """
        texts = list(texts)
        if not texts:
            return []

        # compute embeddings via model
        vecs = embedding_model.embed_texts(texts)
        arr = np.array(vecs, dtype=np.float32)
        dim = arr.shape[1]
        self._init_index(dim)

        cur = self._conn.cursor()
        ids = []
        # insert metadata rows first to get autoincrement ids
        for idx, t in enumerate(texts):
            cur.execute(
                "INSERT INTO metadata (uid, url, chunk_index, meta_json) VALUES (?, ?, ?, ?)",
                (f"{url}#{idx}", url, idx, json.dumps({})),
            )
            ids.append(cur.lastrowid)
        self._conn.commit()

        # faiss expects int64 ids
        np_ids = np.array(ids, dtype=np.int64)
        try:
            self._index.add_with_ids(arr, np_ids)
        except Exception as exc:
            logger.exception("Failed to add vectors to FAISS: %s", exc)
            raise

        return ids

    def search(self, query: str, embedding_model: EmbeddingModel, top_k: Optional[int] = None) -> List[Dict[str, Any]]:
        top_k = top_k or settings.TOP_K
        print(f"[SEARCH] query='{query[:60]}' model={type(embedding_model).__name__} index_loaded={self._index is not None}")
        qvec = np.array(embedding_model.embed_texts([query]), dtype=np.float32)
        if self._index is None:
            # Lazy-load index from disk so newly ingested vectors are visible
            # across different service instances/process lifecycle.
            print(f"[SEARCH] index not loaded — trying to load from {self.index_path}")
            try:
                self.load()
            except Exception as e:
                print(f"[SEARCH] load() failed: {e}")
                return []
            if self._index is None:
                print(f"[SEARCH] index still None after load() — file likely missing: {self.index_path.exists()}")
                return []
            print(f"[SEARCH] index loaded, ntotal={self._index.ntotal}")
        else:
            print(f"[SEARCH] index already in memory, ntotal={self._index.ntotal}")
        D, I = self._index.search(qvec, top_k)
        print(f"[SEARCH] FAISS returned ids={I[0].tolist()} dists={D[0].tolist()}")
        res = []
        for dist, idx in zip(D[0], I[0]):
            if idx == -1:
                continue
            cur = self._conn.cursor()
            cur.execute("SELECT uid, url, chunk_index, meta_json FROM metadata WHERE id = ?", (int(idx),))
            row = cur.fetchone()
            if not row:
                continue
            uid, url, chunk_index, meta_json = row
            res.append({"id": int(idx), "uid": uid, "url": url, "chunk_index": chunk_index, "meta": json.loads(meta_json or "{}"), "score": float(dist)})
        return res

    def save(self) -> None:
        # ensure dir
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        if self._index is None:
            return
        faiss.write_index(self._index, str(self.index_path))

    def load(self) -> None:
        if not self.index_path.exists():
            return
        idx = faiss.read_index(str(self.index_path))
        # ensure it's id map
        if not isinstance(idx, faiss.IndexIDMap):
            idx = faiss.IndexIDMap(idx)
        self._index = idx

    def close(self) -> None:
        try:
            self._conn.close()
        except Exception:
            pass
