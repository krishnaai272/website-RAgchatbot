import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Iterable, List, Optional, Tuple

from app.core.config import settings


class IngestionStore:
    """Simple SQLite-backed store for ingested URLs and document chunks.

    Tables:
    - urls(url TEXT PRIMARY KEY, title TEXT, ingested_at TEXT)
    - documents(id INTEGER PRIMARY KEY AUTOINCREMENT, url TEXT, chunk_index INTEGER, text TEXT)
    """

    def __init__(self, db_path: Optional[Path] = None):
        db_path = db_path or settings.VECTOR_DB_DIR / "ingestion.db"
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._ensure_tables()

    def _ensure_tables(self) -> None:
        cur = self._conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS urls (
                url TEXT PRIMARY KEY,
                title TEXT,
                ingested_at TEXT
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT,
                chunk_index INTEGER,
                text TEXT
            )
            """
        )
        self._conn.commit()

    def has_url(self, url: str) -> bool:
        cur = self._conn.cursor()
        cur.execute("SELECT 1 FROM urls WHERE url = ? LIMIT 1", (url,))
        return cur.fetchone() is not None

    def add_url(self, url: str, title: Optional[str]) -> None:
        cur = self._conn.cursor()
        cur.execute(
            "INSERT OR REPLACE INTO urls (url, title, ingested_at) VALUES (?, ?, ?)",
            (url, title, datetime.utcnow().isoformat()),
        )
        self._conn.commit()

    def add_documents(self, url: str, chunks: Iterable[str]) -> List[int]:
        cur = self._conn.cursor()
        ids: List[int] = []
        for idx, text in enumerate(chunks):
            cur.execute(
                "INSERT INTO documents (url, chunk_index, text) VALUES (?, ?, ?)",
                (url, idx, text),
            )
            ids.append(cur.lastrowid)
        self._conn.commit()
        return ids

    def get_documents_for_url(self, url: str) -> List[Tuple[int, int, str]]:
        cur = self._conn.cursor()
        cur.execute("SELECT id, chunk_index, text FROM documents WHERE url = ? ORDER BY chunk_index", (url,))
        return cur.fetchall()

    def get_document(self, url: str, chunk_index: int) -> Optional[str]:
        """Return the text for a specific URL and chunk_index, or None if not found."""
        cur = self._conn.cursor()
        cur.execute(
            "SELECT text FROM documents WHERE url = ? AND chunk_index = ? LIMIT 1",
            (url, chunk_index),
        )
        row = cur.fetchone()
        return row[0] if row else None

    def close(self) -> None:
        try:
            self._conn.close()
        except Exception:
            pass
