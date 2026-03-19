## Multi-stage Dockerfile for FastAPI app
## Builder: build wheels (reduces final image size by avoiding build deps)
FROM python:3.10-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install build dependencies
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
     build-essential \
     gcc \
     git \
     curl \
     ca-certificates \
     pkg-config \
     libffi-dev \
     cmake \
     libopenblas-dev \
 && rm -rf /var/lib/apt/lists/*

# Copy only requirements first to leverage Docker cache
COPY requirements.txt /app/requirements.txt

# Build wheels for all dependencies into /wheels
RUN python -m pip install --upgrade pip setuptools wheel && \
    pip wheel --no-cache-dir --no-deps --wheel-dir /wheels -r /app/requirements.txt

## Final image: slim and only runtime deps
FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install runtime system deps (minimal)
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
    ca-certificates \
    libffi7 \
 && rm -rf /var/lib/apt/lists/*

# Copy wheels from builder and install
COPY --from=builder /wheels /wheels
COPY requirements.txt /app/requirements.txt
RUN python -m pip install --upgrade pip setuptools && \
    pip install --no-cache-dir /wheels/* || pip install --no-cache-dir -r /app/requirements.txt

# Copy application code
COPY . /app

# Create a non-root user
RUN useradd --create-home --shell /bin/bash appuser \
 && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

# Uvicorn with multiple workers for production
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
