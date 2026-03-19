import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.api.dependencies import get_rag_service


class StubRAG:
    def __init__(self, answer: str, sources=None, fallback: bool = False):
        self._res = {
            "answer": answer,
            "sources": [{"url": s} for s in (sources or [])],
            "used_context": [],
            "fallback": fallback,
        }

    def answer(self, query: str, *args, **kwargs):
        return self._res


def test_ask_success_monkeypatch():
    client = TestClient(app)
    stub = StubRAG("Answer from context.", sources=["https://a.example/1"])
    app.dependency_overrides[get_rag_service] = lambda: stub

    resp = client.post("/api/v1/ask", json={"question": "What is X?"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["answer"] == "Answer from context."
    assert data["sources"] == ["https://a.example/1"]

    app.dependency_overrides.clear()


def test_ask_fallback():
    client = TestClient(app)
    stub = StubRAG("The data is not available in knowledge Base", sources=[], fallback=True)
    app.dependency_overrides[get_rag_service] = lambda: stub

    resp = client.post("/api/v1/ask", json={"question": "Unknown question?"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["answer"] == "The data is not available in knowledge Base"
    assert data["sources"] == []

    app.dependency_overrides.clear()


def test_ask_error_handling():
    client = TestClient(app)

    class ErrorRAG:
        def answer(self, *a, **k):
            raise RuntimeError("broken")

    app.dependency_overrides[get_rag_service] = lambda: ErrorRAG()
    resp = client.post("/api/v1/ask", json={"question": "Will error"})
    assert resp.status_code == 500
    data = resp.json()
    assert "error" in data

    app.dependency_overrides.clear()
