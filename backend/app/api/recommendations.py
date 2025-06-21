from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from ..crud import get_recommendation
from ..schemas import RecommendationOut
from ..database import get_db

router = APIRouter(prefix="/recommendations")

@router.get('', response_model=RecommendationOut)
async def recommend(db: AsyncSession = Depends(get_db)):
    rec = await get_recommendation(db)
    return RecommendationOut(asset=rec.asset, amount=rec.amount)
