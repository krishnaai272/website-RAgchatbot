from __future__ import annotations
import sqlite3
from pathlib import Path
from datetime import datetime
import io
import numpy as np

from app.core.config import settings


class EmbeddingCache:
    """Simple SQLite cache for embeddings keyed by sha256(text+model).

    Stores binary numpy arrays using numpy.save to a blob column.
    """

    def __init__(self, db_path: Path | None = None):
        db_path = db_path or settings.VECTOR_DB_DIR / "embeddings_cache.db"
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._ensure_table()

    def _ensure_table(self):
        cur = self._conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS embeddings (
                key TEXT PRIMARY KEY,
                dim INTEGER,
                vec BLOB,
                created_at TEXT
            )
            """
        )
        self._conn.commit()

    def get(self, key: str):
        cur = self._conn.cursor()
        cur.execute("SELECT dim, vec FROM embeddings WHERE key = ?", (key,))
        row = cur.fetchone()
        if not row:
            return None
        dim, blob = row
        arr = self._blob_to_array(blob, dim)
        return arr

    def set(self, key: str, vec: np.ndarray):
        blob = self._array_to_blob(vec)
        cur = self._conn.cursor()
        cur.execute(
            "INSERT OR REPLACE INTO embeddings (key, dim, vec, created_at) VALUES (?, ?, ?, ?)",
            (key, vec.shape[0], blob, datetime.utcnow().isoformat()),
        )
        self._conn.commit()

    def _array_to_blob(self, arr: np.ndarray) -> bytes:
        bio = io.BytesIO()
        # use numpy.save for reliable roundtrip
        np.save(bio, arr)
        return bio.getvalue()

    def _blob_to_array(self, blob: bytes, dim: int) -> np.ndarray:
        bio = io.BytesIO(blob)
        bio.seek(0)
        arr = np.load(bio)
        return arr

    def close(self):
        try:
            self._conn.close()
        except Exception:
            pass
