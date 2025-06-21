import sys, os
sys.path.insert(0, os.path.abspath("backend"))

from fastapi.testclient import TestClient
from app.main import app


def get_client():
    return TestClient(app)

def test_import_and_list_transactions(tmp_path):
    # create sample CSV
    csv_content = "date,desc,amount\n2025-06-01,coffee,-3.5\n"
    csv_file = tmp_path / "tx.csv"
    csv_file.write_text(csv_content)

    with get_client() as client:
        with csv_file.open("rb") as f:
            response = client.post("/transactions/import", files={"file": ("tx.csv", f, "text/csv")})
            assert response.status_code == 200
            assert response.json()["imported"] == 1

        response = client.get("/transactions?limit=1")
        assert response.status_code == 200
        data = response.json()
    assert len(data) == 1
    assert data[0]["description"] == "coffee"
