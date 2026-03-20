from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.logger import setup_logging, logger
from app.api.v1.routes import router as v1_router
from app.middleware.logging_middleware import LoggingMiddleware
from app.middleware.rate_limit_middleware import RateLimitMiddleware
from app.exceptions import generic_exception_handler, http_exception_handler

setup_logging()

# Disable interactive docs in production for security
docs_url = None if settings.APP_ENV == "production" else "/docs"
redoc_url = None if settings.APP_ENV == "production" else "/redoc"
openapi_url = None if settings.APP_ENV == "production" else "/openapi.json"

app = FastAPI(title=settings.PROJECT_NAME, version=settings.VERSION, docs_url=docs_url, redoc_url=redoc_url, openapi_url=openapi_url)

# CORS
cors_origins = [str(o).rstrip("/") for o in settings.BACKEND_CORS_ORIGINS]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    # Dev-friendly local origins (Vite/React commonly run on varying ports/hosts)
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request logging/timing middleware
app.add_middleware(LoggingMiddleware)

# Rate limiting (per-IP, in-memory)
app.add_middleware(RateLimitMiddleware)

# Exception handlers
app.add_exception_handler(Exception, generic_exception_handler)
app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, lambda request, exc: JSONResponse({"detail": exc.errors()}, status_code=422))

# API versioning
app.include_router(v1_router, prefix="/api/v1")


@app.get("/", include_in_schema=False)
def root():
    return {"message": "Visit /api/v1/docs for API documentation"}
