from pydantic import BaseModel
from datetime import datetime

class TransactionCreate(BaseModel):
    date: datetime
    description: str
    amount: float
    category: str | None = None

class TransactionOut(TransactionCreate):
    id: int

class RecommendationOut(BaseModel):
    asset: str
    amount: float
