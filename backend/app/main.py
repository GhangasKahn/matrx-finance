from fastapi import FastAPI

app = FastAPI(title="Matrix Finance API")

@app.get("/")
async def root():
    return {"message": "Hello, Matrix!"}

@app.get("/health")
async def health():
    return {"status": "ok"}

