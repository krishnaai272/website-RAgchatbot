from typing import List, Optional
import re
import unicodedata
import requests
from bs4 import BeautifulSoup
from langchain.text_splitter import RecursiveCharacterTextSplitter

from app.core.config import settings
from app.ingest.store import IngestionStore
from app.core.logger import logger
from app.vector_store.service import VectorStoreService
from app.vector_store.embeddings import OpenAIEmbedding, HFEmbedding, DeterministicEmbedding, EmbeddingModel


def _clean_html(html: str) -> (str, Optional[str]):
    """Return cleaned text and title extracted from HTML."""
    soup = BeautifulSoup(html, "lxml")
    for s in soup(["script", "style"]):
        s.decompose()
    title_tag = soup.title.string.strip() if soup.title and soup.title.string else None
    # join visible strings
    text = " ".join(soup.stripped_strings)
    return text, title_tag


def _normalize_text(text: str) -> str:
    # Unicode normalize
    text = unicodedata.normalize("NFC", text)
    # collapse whitespace
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _get_embedding_model_for_ingest() -> EmbeddingModel:
    """Create embedding model for ingestion with safe fallbacks.

    Priority:
    1) OpenAI embeddings when `OPENAI_API_KEY` exists and works
    2) Sentence-transformers local model
    3) Deterministic embedding fallback
    """
    api_key = ""
    try:
        api_key = settings.OPENAI_API_KEY_STR or ""
    except Exception:
        api_key = ""

    if api_key.strip():
        try:
            return OpenAIEmbedding(api_key=api_key.strip())
        except Exception as exc:
            logger.warning("OpenAIEmbedding init failed, falling back to local model: %s", exc)

    try:
        return HFEmbedding()
    except Exception as exc:
        logger.warning("HFEmbedding init failed, using DeterministicEmbedding: %s", exc)
        return DeterministicEmbedding()


def ingest_urls(urls: List[str], store: Optional[IngestionStore] = None) -> dict:
    """Ingest a list of URLs. Returns a summary dict.

    Uses HTTP requests to fetch pages, cleans HTML, normalizes text,
    splits into chunks using RecursiveCharacterTextSplitter, and stores chunks and metadata
    in `IngestionStore` (SQLite) to avoid duplicates.
    """
    store = store or IngestionStore()
    summary = {"ingested": [], "skipped": []}
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.CHUNK_SIZE, chunk_overlap=settings.CHUNK_OVERLAP
    )
    vector_service = VectorStoreService()
    try:
        vector_service.load()
    except Exception:
        # index may not exist yet
        pass
    embedding_model = _get_embedding_model_for_ingest()
    print(f"[INGEST] Using embedding model: {type(embedding_model).__name__}")

    for url in urls:
        try:
            if store.has_url(url):
                logger.info("Skipping already ingested URL: %s", url)
                print(f"[INGEST] SKIP {url} — already in ingestion.db (clear ./vector_store/ to re-ingest)")
                summary["skipped"].append(url)
                continue

            response = requests.get(
                url,
                timeout=settings.REQUEST_TIMEOUT,
                headers={"User-Agent": "Mozilla/5.0 (compatible; clientone-ingest/1.0)"},
            )
            response.raise_for_status()

            cleaned, title = _clean_html(response.text)
            combined_text = _normalize_text(cleaned)
            if not combined_text:
                logger.warning("No textual content extracted from %s", url)
                summary["skipped"].append(url)
                continue

            # split into chunks
            chunks = splitter.split_text(combined_text)
            print(f"[INGEST] {url} -> {len(chunks)} chunks extracted")

            # persist
            store.add_url(url, title)
            ids = store.add_documents(url, chunks)
            print(f"[INGEST] {url} -> {len(ids)} chunks saved to SQLite")

            # index in vector store for retrieval
            print(f"[INGEST] {url} -> calling embed_texts for {len(chunks)} chunks ...")
            try:
                vector_ids = vector_service.add_documents(url, chunks, embedding_model)
                vector_service.save()
                print(f"[INGEST] {url} -> {len(vector_ids)} vectors added to FAISS, index saved")
            except Exception as vec_exc:
                print(f"[INGEST] ERROR adding to FAISS for {url}: {vec_exc}")
                logger.exception("Vector indexing failed for %s: %s", url, vec_exc)
                vector_ids = []

            logger.info("Ingested %s -> %d chunks", url, len(ids))
            summary["ingested"].append({"url": url, "title": title, "chunks": len(ids), "indexed_chunks": len(vector_ids)})

        except Exception as exc:
            print(f"[INGEST] ERROR processing {url}: {exc}")
            logger.exception("Failed to ingest %s: %s", url, exc)
            summary.setdefault("errors", []).append({"url": url, "error": str(exc)})

    return summary


def run_ingest_task(urls: Optional[List[str]] = None):
    """Background-compatible wrapper for ingestion tasks.

    If `urls` is None or empty, load from application settings `WEBSITE_URLS`.
    """
    try:
        store = IngestionStore()
        # Load from config if not provided
        if not urls:
            try:
                urls = settings.get_urls()
            except Exception as exc:
                logger.error("No WEBSITE_URLS configured: %s", exc)
                raise

        logger.info("Starting ingestion for URLs: %s", urls)
        res = ingest_urls(urls, store=store)
        logger.info("Background ingest finished: %s", res)
    except Exception:
        logger.exception("Background ingest failed")
