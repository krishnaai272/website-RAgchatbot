from __future__ import annotations
from typing import List, Dict, Any, Optional
import time
from openai import OpenAI, APITimeoutError
from app.core.config import settings
from app.core.logger import logger
from app.retriever.service import Retriever
from app.vector_store.embeddings import EmbeddingModel


class RAGService:
    """Retrieval-Augmented Generation service.

    Responsibilities:
    - Retrieve top-k chunks via a `Retriever`.
    - Assemble a strict prompt: answer ONLY from context; if not found respond with exact phrase.
    - Call OpenAI ChatCompletion with timeout handling and token limits.
    - Return answer text plus source references and used context.
    - Prevent hallucinations by instructing the model to refuse answers not in provided context.
    """

    FALLBACK_MESSAGE = "The data is not available in knowledge Base"

    def __init__(self, retriever: Retriever, embedding_model: EmbeddingModel):
        self.retriever = retriever
        self.embedding_model = embedding_model
        self._client = None
        try:
            api_key = settings.OPENAI_API_KEY_STR if settings.OPENAI_API_KEY_STR else None
            if api_key:
                self._client = OpenAI(api_key=api_key)
            else:
                logger.warning("openai_client_not_initialized", extra={"event": "openai_client_not_initialized", "reason": "missing_api_key"})
        except Exception as exc:
            logger.exception("openai_client_init_error", extra={"event": "openai_client_init_error", "error": str(exc)})
            self._client = None

    def _build_context(self, retrieved: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Select and trim retrieved chunks to fit within `MAX_CONTEXT_CHARS`.

        Returns a list of dicts with keys: `id`, `url`, `chunk_index`, `text`, `similarity`.
        """
        out = []
        total_chars = 0
        max_chars = settings.MAX_CONTEXT_CHARS
        for r in retrieved:
            if r.get("fallback"):
                continue
            text = r.get("text") or ""
            if not text:
                continue
            # If adding this chunk exceeds max_chars, stop
            if total_chars + len(text) > max_chars:
                # partially include a suffix of the text if nothing included yet
                if total_chars == 0:
                    trimmed = text[: max_chars]
                    out.append({**r, "text": trimmed})
                    total_chars += len(trimmed)
                break
            out.append(r)
            total_chars += len(text)
        return out

    def _assemble_prompt(self, query: str, context_chunks: List[Dict[str, Any]]) -> List[Dict[str, str]]:
        """Assemble Chat messages for OpenAI ChatCompletion API.

        We use a system message that enforces strict behavior, then a user message
        that contains the query and the numbered context blocks.
        """
        system = (
            "You are an assistant that must answer ONLY from the provided context. "
            "Do not hallucinate. If the answer cannot be found in the context, reply exactly: '" + self.FALLBACK_MESSAGE + "'. "
            "Cite sources inline using brackets with the source index, e.g., [1], and include a 'Sources' list at the end."
        )

        # Build numbered context blocks
        blocks = []
        for i, c in enumerate(context_chunks, start=1):
            url = c.get("url") or ""
            idx = c.get("chunk_index")
            header = f"[SOURCE {i}] {url}#${idx}"
            blocks.append(f"{header}\n{c.get('text','')}\n")

        context_text = "\n---\n".join(blocks)
        user = (
            f"Use ONLY the following context to answer the question. Do not use outside knowledge.\n\nCONTEXT:\n" + context_text + "\n\nQUESTION:\n" + query + "\n\nRespond with a concise answer and then a 'Sources:' section listing the source indices you used."
        )

        return [{"role": "system", "content": system}, {"role": "user", "content": user}]

    def answer(self, query: str, top_k: Optional[int] = None, similarity_cutoff: Optional[float] = None, timeout: Optional[float] = None, request_id: Optional[str] = None) -> Dict[str, Any]:
        """Perform RAG: retrieve, build prompt, call LLM, and return structured response.

        Returns dict with keys: `answer`, `sources`, `used_context`, `fallback`.
        """
        top_k = top_k or settings.TOP_K
        timeout = timeout or settings.REQUEST_TIMEOUT

        retrieved = self.retriever.retrieve(query, top_k=top_k, similarity_cutoff=similarity_cutoff)
        logger.info("rag_retrieval", extra={"event": "rag_retrieval", "query": query, "retrieved_count": len(retrieved), "request_id": request_id})
        if not retrieved or (len(retrieved) == 1 and retrieved[0].get("fallback")):
            return {"answer": self.FALLBACK_MESSAGE, "sources": [], "used_context": [], "fallback": True}

        # select and trim context
        context_chunks = self._build_context(retrieved)
        logger.info("rag_context_selected", extra={
            "event": "rag_context_selected",
            "query": query,
            "context_chunks": len(context_chunks),
            "chars": sum(len(c.get("text","")) for c in context_chunks),
            "request_id": request_id,
        })
        if not context_chunks:
            return {"answer": self.FALLBACK_MESSAGE, "sources": [], "used_context": [], "fallback": True}

        messages = self._assemble_prompt(query, context_chunks)

        if self._client is None:
            logger.warning(
                "rag_no_llm_client",
                extra={"event": "rag_no_llm_client", "request_id": request_id, "reason": "OpenAI client not configured"},
            )
            return {"answer": self.FALLBACK_MESSAGE, "sources": [], "used_context": context_chunks, "fallback": True}

        try:
            # Ensure model name exists
            model = settings.MODEL_NAME
            start = time.time()
            logger.info("rag_prompt_sent", extra={"event": "rag_prompt_sent", "model": model, "query_length": len(query), "context_blocks": len(context_chunks), "request_id": request_id})
            resp = self._client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=0.0,
                max_tokens=settings.MAX_RESPONSE_TOKENS,
                timeout=timeout,
            )
            duration = time.time() - start
            logger.info("rag_model_response", extra={"event": "rag_model_response", "duration_seconds": round(duration, 3), "request_id": request_id})
        except APITimeoutError:
            logger.exception("openai_timeout", extra={"event": "openai_timeout", "query": query, "request_id": request_id})
            return {"answer": "Request timed out", "sources": [], "used_context": [], "fallback": True}
        except Exception as exc:
            logger.exception("openai_error", extra={"event": "openai_error", "error": str(exc), "request_id": request_id})
            return {"answer": "Error generating answer", "error": str(exc), "fallback": True}

        # extract content
        try:
            content = (resp.choices[0].message.content or "").strip()
        except Exception as exc:
            logger.exception("malformed_response", extra={"event": "malformed_response", "error": str(exc), "request_id": request_id})
            return {"answer": "Error parsing model response", "error": str(exc), "fallback": True}

        # Build simple sources list from used context
        sources = []
        for c in context_chunks:
            sources.append({"url": c.get("url"), "chunk_index": c.get("chunk_index")})

        return {"answer": content, "sources": sources, "used_context": context_chunks, "fallback": False}
