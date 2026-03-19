 # ClientOne — FastAPI + Vite React (Production-ready Starter)

 Overview
 --------
 ClientOne is a production-oriented reference project combining a FastAPI backend (RAG-ready) and a Vite + React frontend chat UI. It includes layered architecture, dependency injection patterns, ingestion and vector store tooling (FAISS), structured JSON logging, request sanitization, rate limiting, and a responsive chat UI.

 This repository is intended as a starting point for deploying a Retrieval-Augmented Generation (RAG) service with a lightweight frontend.

 Key features
 - Clean, layered FastAPI backend with DI and middleware
 - Ingestion pipeline and SQLite metadata store
 - FAISS vector store (filesystem) and embedding cache
 - RAG service using strict prompt and context trimming
 - Structured JSON logs and request IDs
 - In-memory rate limiting (replaceable with Redis for production)
 - Vite + React chat UI with typing indicator, mobile-friendly layout
 - Dockerfiles for backend and frontend, plus docker-compose

 Architecture
 ------------
 Mermaid diagram (render with a tool that supports Mermaid):

 ```mermaid
 flowchart LR
   Browser -->|HTTPS| Nginx[Frontend (nginx)]
   Nginx -->|API calls| Backend[FastAPI Uvicorn]
   Backend --> Ingest[Ingestion Service]
   Ingest --> SQLite[(SQLite - ingestion metadata)]
   Backend --> Vector[FAISS Index on disk]
   Backend --> Embeddings[Embedding service (OpenAI/HF)]
   Backend -->|cached responses| Cache[(TTLCache / optional Redis)]
 ```

 File layout (high level)
 - `app/` — backend source (api, core, middleware, ingest, vector_store, rag)
 - `frontend/` — Vite + React app
 - `Dockerfile` — backend multi-stage image
 - `frontend/Dockerfile` & `frontend/nginx.conf` — frontend build + nginx
 - `docker-compose.yml` — compose for frontend + backend + faiss volume

 Setup (Local)
 ----------------
 1. Python environment (recommended: Windows PowerShell example)

 ```powershell
 cd C:\Users\LT-KRISM\Desktop\clientone
 python -m venv .venv
 . .venv\Scripts\Activate.ps1
 python -m pip install --upgrade pip
 pip install -r requirements.txt
 cp .env.example .env
 # Edit .env and set OPENAI_API_KEY and other vars
 ```

 2. Run backend locally

 ```powershell
 # from repo root
 uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
 ```

 3. Run frontend locally

 ```bash
 cd frontend
 npm install
 npm run dev
 ```

 Setup (Docker)
 ----------------
 Build and run both services using Docker Compose (recommended for local testing):

 ```bash
 cp .env.example .env   # then edit .env
 docker compose up --build
 ```

 This creates two services:
 - Backend: exposed on port `8000` (API)
 - Frontend: served via nginx on port `3000` (maps to container port 80)

 If you prefer running images separately:

 ```bash
 # Backend image
 docker build -t clientone-backend:latest .
 # Frontend image
 docker build -f frontend/Dockerfile -t clientone-frontend:latest frontend/
 ```

 API Documentation
 ------------------
 Base path: `/api/v1`

 Endpoints
 - `GET /api/v1/health` — Returns `{ "status": "ok" }`.
 - `POST /api/v1/ingest` — Body: JSON array of URLs. Starts background ingestion.
 - `POST /api/v1/ask` — Body: `{"question": "..."}`. Returns:

 Request schema (AskRequest)

 ```json
 {
   "question": "string (min 5, max 1000)"
 }
 ```

 Successful response (AskResponse)

 ```json
 {
   "answer": "...",
   "sources": ["https://...", ...]
 }
 ```

 Errors
 - 422: validation or sanitized input too short
 - 429: rate limited (includes `Retry-After` and `X-RateLimit-*` headers)
 - 504: gateway timeout if RAG operation exceeds `REQUEST_TIMEOUT`

 Security and Operational Notes
 ------------------------------
 - CORS: configured via `BACKEND_CORS_ORIGINS` in `.env` (do not use `*` in production).
 - Rate limiting: in-memory per-process token bucket. For a distributed deployment, replace with Redis-based limiter.
 - Docs / OpenAPI: disabled when `APP_ENV=production` for security.
 - FAISS index: persisted to named volume `faiss_data` by default when using `docker-compose`.

 Frontend
 --------
 The frontend is a single-page chat UI implemented using Vite + React. It uses a compact API client with abortable requests, timeout + retry logic, and a `useAsk` hook that manages loading and error state. The UI includes:
 - Typing indicator while waiting for answers
 - Input disabling during requests
 - Mobile-friendly layout and animations

 Testing
 -------
 Frontend unit tests (React Testing Library) are under `frontend/src/components/__tests__`.

 Install test deps and run (example using npm/Jest):

 ```bash
 cd frontend
 npm install
 # If using jest:
 npx jest --watch
 ```

 Backend tests (pytest) can be run from repo root if tests are present:

 ```bash
 # from repo root
 pytest -q
 ```

 Demo instructions (quick)
 ------------------------
 1. Start the stack via Docker Compose:

 ```bash
 docker compose up --build
 ```

 2. Open the frontend at http://localhost:3000 and ask a question.

 3. Or use curl to POST to the API:

 ```bash
 curl -sS -X POST http://localhost:8000/api/v1/ask \
   -H 'Content-Type: application/json' \
   -d '{"question":"What is the status of the system?"}' | jq
 ```

 Screenshots
 -----------
 Add screenshots to `docs/screenshots/` and reference them here. Recommended images:
 - `docs/screenshots/chat.png` — chat UI with a conversation
 - `docs/screenshots/docker-compose.png` — services running

 Operational tips
 ----------------
 - Replace in-memory rate limiting and caches with Redis for multi-replica deployments.
 - For large-scale production use, place FAISS on a shared filesystem or store index snapshots in object storage and load per-replica.
 - Rotate secrets and avoid committing `.env`. Use a secrets manager in production.

 Contributing
 ------------
 PRs are welcome. Please follow repository linting and testing conventions.

 License
 -------
 This project is provided as-is; add your preferred license.

 Contact / Support
 -----------------
 For questions about this starter project, open an issue in the repository.
# FastAPI Clean Architecture (scaffold)

This repository contains a small production-minded scaffold for a FastAPI backend using a layered structure:

- API -> Service -> Core
- Versioned API at `/api/v1`
- Dependency injection via provider functions
- Middleware for logging and request timing
- CORS enabled via settings
- `/api/v1/health` endpoint
- Global exception handlers

Quick start

```bash
python -m pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
```

API docs: http://localhost:8000/api/v1/docs
