from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from typing import List
from fastapi.responses import JSONResponse

from app.api.dependencies import get_item_service, get_rag_service
from app.services.item_service import ItemService
from app.models.schemas import Item
from app.ingest.processor import ingest_urls
from app.ingest.store import IngestionStore
from app.api.v1.schemas import AskRequest, AskResponse
from app.rag.service import RAGService
from app.core.logger import logger
from fastapi import Request
from app.core.config import settings
from app.core.sanitizer import sanitize_question
import asyncio
from app.api.dependencies import get_qa_cache
from cachetools import TTLCache


router = APIRouter()


@router.get("/health", tags=["health"])
async def health():
    return {"status": "ok"}


@router.get("/items/{item_id}", response_model=Item, tags=["items"])
def read_item(item_id: int, service: ItemService = Depends(get_item_service)):
    item = service.get_item(item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    return item


@router.post("/ingest", tags=["ingest"])
async def ingest_endpoint(urls: List[str]):
    """Ingest URLs synchronously — returns full result with chunk counts and any errors."""

    def _run():
        store = IngestionStore()
        return ingest_urls(urls, store=store)

    try:
        result = await asyncio.to_thread(_run)
    except Exception as exc:
        logger.exception("Ingest failed: %s", exc)
        return JSONResponse(status_code=500, content={"error": str(exc)})
    return result


@router.get("/debug/status", tags=["debug"])
async def debug_status():
    """Inspect the current state of the vector store, ingestion DB, embedding model, and RAG client."""
    from app.api.dependencies import get_vector_store, get_embedding_model, get_rag_service as _get_rag

    vs = get_vector_store()
    em = get_embedding_model()
    rag = _get_rag()

    # Force-reload the FAISS index so we always see the latest on-disk state
    try:
        vs.load()
    except Exception as load_err:
        pass

    index_file = vs.index_path
    index_exists = index_file.exists()
    index_size_bytes = index_file.stat().st_size if index_exists else 0
    index_ntotal = int(vs._index.ntotal) if vs._index is not None else -1

    try:
        cur = vs._conn.cursor()
        cur.execute("SELECT COUNT(*) FROM metadata")
        meta_rows = cur.fetchone()[0]
    except Exception:
        meta_rows = -1

    try:
        store = IngestionStore()
        c = store._conn.cursor()
        c.execute("SELECT COUNT(*) FROM urls")
        url_rows = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM documents")
        doc_rows = c.fetchone()[0]
        c.execute("SELECT url, title, ingested_at FROM urls")
        ingested_urls = [{"url": r[0], "title": r[1], "ingested_at": r[2]} for r in c.fetchall()]
    except Exception as e:
        url_rows = doc_rows = -1
        ingested_urls = [{"error": str(e)}]

    return {
        "vector_store": {
            "index_file": str(index_file),
            "index_exists": index_exists,
            "index_size_bytes": index_size_bytes,
            "index_ntotal": index_ntotal,
            "metadata_rows": meta_rows,
        },
        "ingestion_store": {
            "url_count": url_rows,
            "document_count": doc_rows,
            "ingested_urls": ingested_urls,
        },
        "embedding_model": type(em).__name__,
        "rag_llm_client_ok": rag._client is not None,
    }


@router.post("/ask", response_model=AskResponse, tags=["qa"])
async def ask_endpoint(
    payload: AskRequest, request: Request, rag: RAGService = Depends(get_rag_service)
):
    """Answer the user's question using the RAG service.

    Returns structured error responses on failure.
    """
    # sanitize input
    question = sanitize_question(payload.question)

    # Validate after sanitization
    if not question or len(question) < 3:
        return JSONResponse(status_code=422, content={"error": {"code": "invalid_input", "message": "Question is invalid or too short after sanitization"}})
    if len(question) > settings.MAX_QUESTION_LENGTH:
        return JSONResponse(status_code=413, content={"error": {"code": "too_long", "message": "Question exceeds maximum allowed length"}})

    # check cache
    cache: TTLCache = get_qa_cache()
    cache_key = f"qa:{question}"
    if cache_key in cache:
        cached = cache[cache_key]
        return JSONResponse(status_code=200, content=cached)

    # Run RAG in a thread and enforce server-side timeout
    try:
        timeout = settings.REQUEST_TIMEOUT
        request_id = getattr(request.state, "request_id", None)
        res = await asyncio.wait_for(asyncio.to_thread(rag.answer, question, None, None, timeout, request_id), timeout=timeout)
    except asyncio.TimeoutError:
        logger.exception("RAG request timed out")
        return JSONResponse(status_code=504, content={"error": {"code": "timeout", "message": "Request timed out"}})
    except Exception as exc:
        logger.exception("RAG service failure: %s", exc)
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "internal_error", "message": "Internal server error", "details": str(exc)}},
        )

    if res.get("fallback"):
        payload_out = {"answer": res.get("answer"), "sources": []}
        # cache negative answer as well to reduce load
        cache[cache_key] = payload_out
        return JSONResponse(status_code=200, content=payload_out)

    answer = res.get("answer", "")
    sources = [s.get("url") for s in res.get("sources", []) if s.get("url")]
    payload_out = {"answer": answer, "sources": sources}
    cache[cache_key] = payload_out

    return JSONResponse(status_code=200, content=payload_out)
