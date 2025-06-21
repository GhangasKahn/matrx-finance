from fastapi import FastAPI, UploadFile, File, Depends, HTTPException
from sqlmodel import select

from .models import Transaction
from .database import init_db, get_session

app = FastAPI(title="Matrix Finance API")


@app.on_event("startup")
def on_startup():
    init_db()

@app.get("/")
async def root():
    return {"message": "Hello, Matrix!"}

@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/transactions/import")
async def import_transactions(file: UploadFile = File(...), session=Depends(get_session)):
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files are supported")
    contents = await file.read()
    lines = contents.decode().splitlines()
    imported = 0
    for line in lines[1:]:
        date, desc, amount, *rest = line.split(",")
        txn = Transaction(date=date, description=desc, amount=float(amount))
        session.add(txn)
        imported += 1
    session.commit()
    return {"imported": imported}


@app.get("/transactions")
async def list_transactions(limit: int = 10, session=Depends(get_session)):
    stmt = select(Transaction).order_by(Transaction.id.desc()).limit(limit)
    results = session.exec(stmt).all()
    return results

