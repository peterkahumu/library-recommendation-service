import asyncio
import os
import httpx
import asyncpg
from dotenv import load_dotenv
import logging

# Key literature: McCrae & Costa (2003), Furnham (2013), Adnan (2020)
# Vector embeddings mapped to stylistic elements.

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

load_dotenv()

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://host.containers.internal:11434")
MODEL_NAME = "nomic-embed-text"

async def get_embedding(client: httpx.AsyncClient, text: str) -> list[float]:
    response = await client.post(
        f"{OLLAMA_URL}/api/embed",
        json={
            "model": MODEL_NAME,
            "input": text
        },
        timeout=60.0
    )
    response.raise_for_status()
    # The /api/embed endpoint returns a list of lists under 'embeddings'
    return response.json()["embeddings"][0]

async def main():
    logger.info("Connecting to the database...")
    conn = await asyncpg.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        user=os.getenv("DB_USER", "library_management"),
        password=os.getenv("DB_PASSWORD", "library_management"),
        database=os.getenv("DB_NAME", "library_management")
    )

    logger.info("Fetching books without embeddings...")
    books = await conn.fetch('''
        SELECT b.book_id, b.title, b.author, b.description, array_agg(g.name) as genres
        FROM books_book b
        LEFT JOIN books_book_genre bg ON b.book_id = bg.book_id
        LEFT JOIN books_genre g ON bg.genre_id = g.id
        WHERE b.embedding IS NULL
        GROUP BY b.book_id;
    ''')

    if not books:
        logger.info("No more books to embed.")
        await conn.close()
        return

    logger.info(f"Found {len(books)} books to embed. Processing batch...")

    async with httpx.AsyncClient() as client:
        for book in books:
            try:
                genres_str = ", ".join(filter(None, book['genres'])) if book['genres'] else "None"
                text = f"{book['title']} by {book['author']}. {book['description']}. Genres: {genres_str}"
                logger.info(f"Generating embedding for: {book['title']}")
                
                embedding = await get_embedding(client, text)
                embedding_str = "[" + ",".join(map(str, embedding)) + "]"
                
                await conn.execute('''
                    UPDATE books_book 
                    SET embedding = $1::vector 
                    WHERE book_id = $2
                ''', embedding_str, book['book_id'])
                
            except Exception as e:
                logger.error(f"Failed to process book {book['title']}: {e}")

    logger.info("Finished batch. Run again to process more.")
    await conn.close()

if __name__ == "__main__":
    asyncio.run(main())
