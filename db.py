import os
import asyncio
import asyncpg
import logging
from typing import List, Dict, Any
from personality_engine import get_genre_weights

logger = logging.getLogger(__name__)

db_pool = None

async def init_db():
    global db_pool
    retries = 10
    for i in range(retries):
        try:
            db_pool = await asyncpg.create_pool(
                host=os.getenv("DB_HOST", "db"),
                port=os.getenv("DB_PORT", "5432"),
                user=os.getenv("DB_USER", "library_management"),
                password=os.getenv("DB_PASSWORD", "library_management"),
                database=os.getenv("DB_NAME", "library_management")
            )
            logger.info("Database connection established.")
            break
        except Exception as e:
            if i < retries - 1:
                logger.warning(f"Database connection failed, retrying in 3 seconds... ({e})")
                await asyncio.sleep(3)
            else:
                logger.error("Could not connect to the database after several retries.")
                raise

async def close_db():
    global db_pool
    if db_pool:
        await db_pool.close()

async def get_user_profile(user_id: str) -> Dict[str, float]:
    async with db_pool.acquire() as conn:
        row = await conn.fetchrow('''
            SELECT openness, conscientiousness, extraversion, agreeableness, neuroticism
            FROM accounts_personalityprofile
            WHERE user_id = $1::uuid
        ''', user_id)
        if row:
            return dict(row)
        return None

async def get_recommendations_by_personality(user_id: str) -> List[Dict[str, Any]]:
    profile = await get_user_profile(user_id)
    if not profile:
        return []

    genre_weights = get_genre_weights(profile)

    # Take the top 5 genres by accumulated weight.
    # Because get_genre_weights is continuous, this always yields a meaningful
    # set of genres even for users with moderate/neutral trait scores.
    top_genres = [g.upper() for g in list(genre_weights.keys())[:5]]

    async with db_pool.acquire() as conn:
        rows = await conn.fetch('''
            WITH UserTransactions AS (
                SELECT book_id FROM book_circulation_transaction WHERE user_id = $1::uuid
            ),
            MatchingBooks AS (
                SELECT b.book_id, b.title, b.author, g.name as genre_name, b.cover_image
                FROM books_book b
                JOIN books_book_genre bg ON b.book_id = bg.book_id
                JOIN books_genre g ON bg.genre_id = g.id
                WHERE b.copies_available > 0
                  AND UPPER(g.name) = ANY($2::varchar[])
                  AND b.book_id NOT IN (SELECT book_id FROM UserTransactions)
                LIMIT 100
            )
            SELECT book_id, title, author, genre_name, cover_image
            FROM MatchingBooks
            ORDER BY random()
            LIMIT 5;
        ''', user_id, top_genres)
        
        recs = []
        for row in rows:
            recs.append({
                "book_id": str(row["book_id"]),
                "title": row["title"],
                "author": row["author"],
                "cover_image": str(row.get("cover_image", "books/default_book.png")),
                "reason": f"Matches your personality traits leaning towards {row['genre_name'].title()}."
            })
        return recs

async def get_similar_books(book_id: str, limit: int = 5) -> List[Dict[str, Any]]:
    async with db_pool.acquire() as conn:
        row = await conn.fetchrow('''
            SELECT embedding FROM books_book WHERE book_id = $1::uuid
        ''', book_id)
        
        if not row or not row['embedding']:
            return []
            
        embedding_str = row['embedding']
        
        rows = await conn.fetch('''
            SELECT b.book_id, b.title, b.author, b.cover_image, 1 - (b.embedding <=> $1::vector) AS similarity
            FROM books_book b
            WHERE b.book_id != $2::uuid AND b.embedding IS NOT NULL
            ORDER BY b.embedding <=> $1::vector
            LIMIT $3;
        ''', embedding_str, book_id, limit)
        
        recs = []
        for r in rows:
            recs.append({
                "book_id": str(r["book_id"]),
                "title": r["title"],
                "author": r["author"],
                "cover_image": str(r.get("cover_image", "books/default_book.png")),
            })
        return recs
