import tempfile
from pathlib import Path
from app.ingest.store import IngestionStore
from app.retriever.service import Retriever


class DummyVectorStore:
    def __init__(self, hits):
        # hits is list of dicts matching VectorStoreService.search output
        self.hits = hits

    def search(self, *args, **kwargs):
        return self.hits


class DummyEmbedding:
    def embed_texts(self, texts):
        # return a fixed-size dummy embedding
        return [[0.0] * 8 for _ in texts]


def test_retriever_returns_chunks_and_metadata():
    with tempfile.TemporaryDirectory() as td:
        dbpath = Path(td) / "ingest.db"
        store = IngestionStore(db_path=dbpath)
        url = "https://example.com/page"
        # add one chunk
        store.add_url(url, "Title")
        chunks = ["This is chunk 0 text."]
        store.add_documents(url, chunks)

        # prepare dummy vector store search to return one hit
        hits = [
            {"id": 1, "uid": f"{url}#0", "url": url, "chunk_index": 0, "meta": {}, "score": 0.1}
        ]
        vs = DummyVectorStore(hits)
        retriever = Retriever(vs, DummyEmbedding(), store=store)

        results = retriever.retrieve("some query", top_k=1)
        assert isinstance(results, list)
        assert results[0]["url"] == url
        assert results[0]["chunk_index"] == 0
        assert "text" in results[0]
        assert results[0]["text"] == "This is chunk 0 text."


def test_retriever_fallback_when_no_hits():
    with tempfile.TemporaryDirectory() as td:
        dbpath = Path(td) / "ingest.db"
        store = IngestionStore(db_path=dbpath)
        vs = DummyVectorStore([])
        retriever = Retriever(vs, DummyEmbedding(), store=store)
        res = retriever.retrieve("no hits query", top_k=3)
        assert isinstance(res, list)
        assert len(res) == 1
        assert res[0].get("fallback") is True
