from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
import time
import uuid
from app.core.logger import logger


class LoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        start = time.time()
        client_ip = request.client.host if request.client else "unknown"
        logger.info("request_start", extra={
            "event": "request_start",
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "query": str(request.url.query),
            "client_ip": client_ip,
        })
        try:
            response: Response = await call_next(request)
        except Exception:
            logger.exception("request_exception", extra={
                "event": "request_exception",
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "client_ip": client_ip,
            })
            raise
        process_time = time.time() - start
        logger.info("request_end", extra={
            "event": "request_end",
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
            "client_ip": client_ip,
            "latency_seconds": round(process_time, 6),
        })
        response.headers.setdefault("X-Process-Time", f"{process_time:.4f}")
        response.headers.setdefault("X-Request-Id", request_id)
        return response
