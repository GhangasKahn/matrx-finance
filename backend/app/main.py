from fastapi import FastAPI
from .api import transactions, recommendations, health
from .database import engine, Base
import asyncio

app = FastAPI(title='Matrix Finance API')
app.include_router(health.router)
app.include_router(transactions.router)
app.include_router(recommendations.router)


async def init_models():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

asyncio.run(init_models())
