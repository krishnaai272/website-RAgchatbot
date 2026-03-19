from typing import Optional
import sqlite3
from pathlib import Path

from app.models.schemas import Item
from app.core.config import settings


class ItemService:
    """Lightweight SQLite-backed ItemService used for examples and tests.

    This avoids placeholder code while remaining small and embeddable.
    For production use replace with your real persistence layer.
    """

    def __init__(self, db_path: Path | None = None):
        db_path = db_path or settings.VECTOR_DB_DIR / "items.db"
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._ensure_table()

    def _ensure_table(self) -> None:
        cur = self._conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS items (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL
            )
            """
        )
        self._conn.commit()

    def get_item(self, item_id: int) -> Optional[Item]:
        cur = self._conn.cursor()
        cur.execute("SELECT id, name FROM items WHERE id = ? LIMIT 1", (item_id,))
        row = cur.fetchone()
        if not row:
            return None
        return Item(id=int(row[0]), name=row[1])

    def close(self) -> None:
        try:
            self._conn.close()
        except Exception:
            pass
