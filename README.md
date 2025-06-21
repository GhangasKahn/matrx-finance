# Matrix Finance

Matrix Finance is a self-hosted personal finance platform featuring a FastAPI backend, React frontend, and optional machine‑learning services. This repository contains everything needed to run the stack locally using Docker Compose.

## Quick start

1. **Launch services**

   ```bash
   docker-compose up --build
   ```

   Backend available at [http://localhost:8000](http://localhost:8000)
   Frontend available at [http://localhost:5173](http://localhost:5173)

2. **Import a CSV**

   Use the `/transactions/import` endpoint to upload a CSV with `date`, `description`, `amount`, and optional `category` columns.

   ```bash
   curl -F file=@transactions.csv http://localhost:8000/transactions/import
   ```

3. **View transactions and recommendations**

   The front-end automatically fetches the latest transactions and a sample recommendation.

## Environment variables

Backend reads the database connection from `backend/.env`.

```
DATABASE_URL=postgresql+asyncpg://matrix:matrix@db:5432/matrix_finance
```

## Contributing

Pull requests are welcome. Please run the tests before submitting changes:

```bash
pytest
```

---

Contact: maintainer@example.com
