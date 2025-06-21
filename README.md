# Matrix Finance

This repository contains the starting point for a personal finance platform. The back‑end uses FastAPI and exposes a simple health endpoint. More features can be layered on as described in the included blueprint.

## Running the API

Install dependencies and start the development server:

```bash
pip install -r backend/requirements.txt
uvicorn backend.app.main:app --reload
```

Open [http://localhost:8000/health](http://localhost:8000/health) to verify the service returns `{"status": "ok"}`.
