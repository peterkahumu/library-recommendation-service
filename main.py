import os
import logging
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from contextlib import asynccontextmanager

from db import init_db, close_db, get_recommendations_by_personality, get_similar_books
from personality_engine import get_genre_weights

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield
    await close_db()

app = FastAPI(title="Recommendation Service", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class PersonalityRequest(BaseModel):
    user_id: str

class SimilarityRequest(BaseModel):
    book_id: str
    limit: int = 5

@app.get("/health")
async def health():
    return {"status": "healthy"}

@app.post("/recommend/personality")
async def recommend_personality(request: PersonalityRequest):
    try:
        recommendations = await get_recommendations_by_personality(request.user_id)
        return {"status": "success", "recommendations": recommendations}
    except Exception as e:
        logger.error(f"Error in /recommend/personality: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/recommend/similar")
async def recommend_similar(request: SimilarityRequest):
    try:
        recommendations = await get_similar_books(request.book_id, request.limit)
        return {"status": "success", "recommendations": recommendations}
    except Exception as e:
        logger.error(f"Error in /recommend/similar: {e}")
        raise HTTPException(status_code=500, detail=str(e))
