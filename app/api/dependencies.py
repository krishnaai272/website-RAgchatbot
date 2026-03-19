from app.services.item_service import ItemService
from app.vector_store.service import VectorStoreService
from app.vector_store.embeddings import OpenAIEmbedding, HFEmbedding, DeterministicEmbedding, EmbeddingModel
from app.retriever.service import Retriever
from app.rag.service import RAGService
from app.core.config import settings
from typing import Optional

# Simple singletons to avoid reinitializing heavy objects
_vector_store_singleton: Optional[VectorStoreService] = None
_embedding_model_singleton: Optional[EmbeddingModel] = None
_retriever_singleton: Optional[Retriever] = None
_rag_singleton: Optional[RAGService] = None
# QA result cache
from cachetools import TTLCache

_qa_cache: TTLCache | None = None


def get_qa_cache() -> TTLCache:
    global _qa_cache
    if _qa_cache is None:
        _qa_cache = TTLCache(maxsize=settings.CACHE_MAXSIZE, ttl=settings.CACHE_TTL_SECONDS)
    return _qa_cache


def get_item_service() -> ItemService:
    # Per-request creation; swap for DI container or DB session factory in prod
    return ItemService()


def get_vector_store() -> VectorStoreService:
    global _vector_store_singleton
    if _vector_store_singleton is None:
        _vector_store_singleton = VectorStoreService()
        try:
            _vector_store_singleton.load()
        except Exception:
            # index may not exist yet; ignore
            pass
    return _vector_store_singleton


def get_embedding_model() -> EmbeddingModel:
    global _embedding_model_singleton
    if _embedding_model_singleton is None:
        # Prefer OpenAI only when API key is non-empty; otherwise try HF.
        # Never raise from dependency construction.
        api_key = ""
        try:
            api_key = settings.OPENAI_API_KEY_STR or ""
        except Exception:
            api_key = ""

        if api_key.strip():
            try:
                _embedding_model_singleton = OpenAIEmbedding(api_key=api_key.strip())
                return _embedding_model_singleton
            except Exception:
                # fall through to HF
                pass

        try:
            _embedding_model_singleton = HFEmbedding()
        except Exception:
            # final fallback: deterministic local embedding (no external deps)
            _embedding_model_singleton = DeterministicEmbedding()
    return _embedding_model_singleton


def get_retriever() -> Retriever:
    global _retriever_singleton
    if _retriever_singleton is None:
        vs = get_vector_store()
        em = get_embedding_model()
        _retriever_singleton = Retriever(vs, em)
    return _retriever_singleton


def get_rag_service() -> RAGService:
    global _rag_singleton
    if _rag_singleton is None:
        retriever = get_retriever()
        embedding = get_embedding_model()
        _rag_singleton = RAGService(retriever, embedding)
    return _rag_singleton
