# Matrix Finance

This repository contains the starting point for a personal finance platform. The back‑end uses FastAPI with a small SQLite database. It exposes routes to import and list transactions as well as a health endpoint. More features can be layered on as described in the included blueprint.

## Running the API

Install dependencies and start the development server:

```bash
pip install -r backend/requirements.txt
uvicorn backend.app.main:app --reload
```

Open [http://localhost:8000/health](http://localhost:8000/health) to verify the service returns `{"status": "ok"}`.

To import transactions from a CSV file with columns `date`, `desc`, and `amount`, run:

```bash
curl -F "file=@example.csv" http://localhost:8000/transactions/import
```

List recent transactions with:

```bash
curl http://localhost:8000/transactions?limit=5
```
