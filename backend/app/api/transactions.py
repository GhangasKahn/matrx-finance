from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from ..crud import create_transaction, get_transactions
from ..schemas import TransactionCreate, TransactionOut
from ..database import get_db
import csv, io

router = APIRouter(prefix="/transactions")

@router.post('/import', status_code=201)
async def import_transactions(file: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    data = await file.read()
    txt = data.decode()
    reader = csv.DictReader(io.StringIO(txt))
    for row in reader:
        txn = TransactionCreate(
            date=row['date'], description=row['description'], amount=float(row['amount']), category=row.get('category')
        )
        await create_transaction(db, txn)
    return {'imported': True}

@router.get('', response_model=list[TransactionOut])
async def list_transactions(limit: int = 15, db: AsyncSession = Depends(get_db)):
    return await get_transactions(db, limit)
