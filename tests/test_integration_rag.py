import tempfile
from pathlib import Path
from fastapi.testclient import TestClient
import openai

from app.main import app
from app.ingest.store import IngestionStore
from app.retriever.service import Retriever
from app.vector_store.embeddings import EmbeddingModel
from app.api.dependencies import get_rag_service
from app.rag.service import RAGService


class DummyVectorStore:
    def __init__(self, hits):
        self.hits = hits

    def search(self, *args, **kwargs):
        return self.hits


class DummyEmbedding(EmbeddingModel):
    def embed_texts(self, texts):
        return [[0.0] * 8 for _ in texts]


def test_full_rag_flow(monkeypatch):
    # prepare ingestion DB with one chunk
    with tempfile.TemporaryDirectory() as td:
        dbpath = Path(td) / "ingest.db"
        store = IngestionStore(db_path=dbpath)
        url = "https://example.com/doc"
        store.add_url(url, "Example Doc")
        chunks = ["This is an example chunk containing the answer: 42."]
        store.add_documents(url, chunks)

        # prepare dummy vector store to return a single hit referencing the chunk
        hits = [
            {"id": 1, "uid": f"{url}#0", "url": url, "chunk_index": 0, "meta": {}, "score": 0.05}
        ]
        vs = DummyVectorStore(hits)
        emb = DummyEmbedding()
        retriever = Retriever(vs, emb, store=store)
        rag = RAGService(retriever, emb)

        # patch OpenAI ChatCompletion to return a deterministic response
        def fake_create(*args, **kwargs):
            return {
                "choices": [
                    {"message": {"content": "42\n\nSources:\n[1]"}}
                ]
            }

        monkeypatch.setattr(openai.ChatCompletion, "create", fake_create)

        # override dependency to use our RAG instance
        app.dependency_overrides[get_rag_service] = lambda: rag
        client = TestClient(app)

        resp = client.post("/api/v1/ask", json={"question": "What is the answer?"})
        assert resp.status_code == 200
        data = resp.json()
        assert "answer" in data
        assert data["answer"].startswith("42")
        assert "sources" in data
        assert url in data["sources"]

        app.dependency_overrides.clear()
