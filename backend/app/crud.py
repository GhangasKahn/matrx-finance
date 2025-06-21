from sqlalchemy.future import select
from sqlalchemy.ext.asyncio import AsyncSession
from .models import Transaction, Recommendation
from .schemas import TransactionCreate

async def create_transaction(db: AsyncSession, txn: TransactionCreate):
    obj = Transaction(**txn.dict())
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj

async def get_transactions(db: AsyncSession, limit: int = 15):
    result = await db.execute(select(Transaction).order_by(Transaction.date.desc()).limit(limit))
    return result.scalars().all()

async def get_recommendation(db: AsyncSession):
    result = await db.execute(select(Recommendation).order_by(Recommendation.id.desc()).limit(1))
    return result.scalars().first() or Recommendation(asset='VTI', amount=0)
