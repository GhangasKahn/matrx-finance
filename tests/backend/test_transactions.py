import pytest, io
from httpx import AsyncClient, ASGITransport
from backend.app.main import app

@pytest.mark.asyncio
async def test_import_and_list(tmp_path):
    data = 'date,description,amount\n2025-06-01,Test,100.0'
    file = io.BytesIO(data.encode())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url='http://test') as ac:
        resp = await ac.post('/transactions/import', files={'file':('test.csv', file, 'text/csv')})
        assert resp.status_code == 201
        list_resp = await ac.get('/transactions?limit=1')

    assert list_resp.json()[0]['description'] == 'Test'
