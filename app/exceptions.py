from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi import HTTPException
from app.core.logger import logger


async def http_exception_handler(request: Request, exc: HTTPException):
    request_id = getattr(request.state, "request_id", None)
    logger.warning("http_error", extra={
        "event": "http_error",
        "request_id": request_id,
        "method": request.method,
        "path": request.url.path,
        "status_code": exc.status_code,
        "detail": exc.detail,
    })
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)


async def generic_exception_handler(request: Request, exc: Exception):
    request_id = getattr(request.state, "request_id", None)
    logger.exception("unhandled_exception", extra={
        "event": "unhandled_exception",
        "request_id": request_id,
        "method": request.method,
        "path": request.url.path,
    })
    return JSONResponse({"detail": "Internal Server Error", "request_id": request_id}, status_code=500)
