# HSCode Backend

## Overview

The **HSCode Backend** is a FastAPI service that powers the HS code suggestion workflow for Bee Logistics. It orchestrates a multi‑layer pipeline:

1. **Layer 3 – Data Extraction** – OCR, image analysis, barcode decoding, and LLM‑based normalization.
2. **Layer 4 – Vectorisation & Retrieval** – BGE‑M3 embeddings + hybrid Qdrant/BM25 search to fetch candidate HS codes.
3. **Layer 5 – Reranking & Generation** – BGE‑reranker‑v2 followed by LLM reasoning that produces a ranked list with confidence scores and explanatory rationale.

The pipeline runs asynchronously via **Celery** (Redis broker) so that the API can return a `task_id` immediately while the heavy processing happens in the background.

## Project Structure
```
hs-code-backend/
├─ app/
│   ├─ __init__.py
│   ├─ main.py                 # FastAPI entry point, CORS, router registration
│   ├─ core/
│   │   ├─ __init__.py
│   │   └─ config.py           # Pydantic Settings (environment variables)
│   ├─ models/
│   │   ├─ __init__.py
│   │   └─ schemas.py          # Pydantic request/response models
│   ├─ api/
│   │   ├─ __init__.py
│   │   └─ routes/
│   │       ├─ __init__.py
│   │       ├─ health.py       # GET /health
│   │       └─ suggest.py      # POST /suggest, GET /suggest/{task_id}
│   ├─ services/
│   │   ├─ __init__.py
│   │   ├─ ocr_service.py
│   │   ├─ cv_service.py
│   │   ├─ barcode_service.py
│   │   ├─ nlp_service.py
│   │   ├─ embedding_service.py
│   │   ├─ retrieval_service.py
│   │   ├─ rerank_service.py
│   │   └─ generation_service.py
│   ├─ pipeline.py            # Orchestrates the 5‑layer flow
│   └─ worker/
│       ├─ __init__.py
│       ├─ celery_app.py       # Celery configuration (Redis broker/backend)
│       └─ tasks.py            # Celery task that runs the pipeline
├─ Dockerfile                  # Build image for the API
├─ docker-compose.yml          # Spins up API, worker, Postgres, Redis, Qdrant
├─ requirements.txt           # Python dependencies
├─ .env.example                # Template for environment variables
└─ README.md                  # You are reading it!
```

## Prerequisites
- **Python 3.11** (or newer)
- **Docker Compose** (optional, for containerised deployment)
- **Node / npm** is **not** required for the backend.

## Environment Variables
Create a `.env` file at the project root (copy from `.env.example`). The essential variables are:
```dotenv
POSTGRES_DSN=postgresql://<user>:<password>@localhost:5432/<db_name>
REDIS_URL=redis://localhost:6379/0
QDRANT_URL=http://localhost:6333
LLM_URL=http://localhost:8000   # URL of the LLM service used by NLP / Generation
```
Adjust the values to match your local or production infrastructure.

## Setup & Installation (local development)
```bash
# 1. Clone the repository (if not already)
git clone <repo-url>
cd hs-code-backend

# 2. Create a virtual environment
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Copy environment template and edit variables
cp .env.example .env
# Edit .env with your credentials
```
### Run the API
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
The service will be reachable at `http://localhost:8000`.

### Run the Celery worker (in a separate terminal)
```bash
celery -A app.worker.celery_app worker --loglevel=info
```
The worker listens for `process_suggestion` tasks and executes the full pipeline.

## Docker Compose (quick start)
```bash
# From the repository root
docker compose up --build
```
This will start five containers:
- **api** – FastAPI server (exposes port 8000)
- **worker** – Celery worker
- **postgres** – PostgreSQL database
- **redis** – Redis broker/backend for Celery
- **qdrant** – Vector‑search database

You can stop everything with `docker compose down`.

## API Endpoints
| Method | Path | Description |
|--------|------|-------------|
| **GET** | `/health/` | Simple health check – returns `{ "status": "ok" }` |
| **POST** | `/suggest/` | Accepts a `SuggestRequest` (description, images, barcode, documents). Returns **202** with a JSON body `{ "task_id": "<celery-id>" }`. |
| **GET** | `/suggest/{task_id}` | Poll for the result of a previously submitted suggestion. Returns a `SuggestResult` containing the status (`pending`, `completed`, `failed`) and, when completed, an array of `HSCodeSuggestion` objects. |

### Pydantic Schemas (excerpt)
```python
class SuggestRequest(BaseModel):
    description: Optional[str] = None
    images: Optional[List[str]] = None  # base64 strings or URLs
    barcode: Optional[List[str]] = None
    documents: Optional[List[str]] = None

class HSCodeSuggestion(BaseModel):
    rank: int
    hs_code: str
    description: str
    confidence: float  # 0‑100 %
    rationale: Optional[str] = None
```

## Development Tips
- **Hot‑reload**: `uvicorn app.main:app --reload` picks up code changes automatically.
- **Celery inspection**: `celery -A app.worker.celery_app inspect active` shows running tasks.
- **Database migrations**: Use Alembic (not included yet) if you need schema changes.
- **Logging**: The API uses the standard `logging` module; adjust `app/core/config.py` to change log level.

## Testing
Add your own tests under a `tests/` directory and run:
```bash
pytest
```
(Tests are not part of the current scaffold but are highly recommended.)

## License
This project is provided under the **MIT License** – feel free to adapt and extend it for your own logistics solutions.

---
*Happy coding! 🚀*
