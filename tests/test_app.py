import sys, os; sys.path.insert(0, os.path.abspath("backend"))
from fastapi.testclient import TestClient

from app.main import app


def get_client():
    return TestClient(app)


def test_root():
    with get_client() as client:
        response = client.get("/")
        assert response.status_code == 200
        assert response.json() == {"message": "Hello, Matrix!"}


def test_health():
    with get_client() as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}
