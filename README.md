# Recommendation Service

This service provides book recommendations for the [LibraryManagement](http://github.com/peterkahumu/Library-Management) project. It exposes two primary APIs:

- `POST /recommend/personality` — recommend books for a user based on their personality profile.
- `POST /recommend/similar` — recommend books similar to a given book using vector embeddings.

The service is implemented as a small FastAPI application and depends on the project's PostgreSQL database (with `pgvector` support) and an embedding provider used by the embedding script.

## Architecture & components

- `main.py` — FastAPI app and HTTP endpoints. Uses an async lifespan handler to initialise and close the database pool.
- `db.py` — Async database connection pool (`asyncpg`) and core recommendation queries:
  - `get_recommendations_by_personality(user_id)` — fetches user personality traits, computes genre weights (via `personality_engine.get_genre_weights`) and queries books that match the top genres.
  - `get_similar_books(book_id, limit)` — looks up the stored embedding for a book and queries the `books_book` table using pgvector distance to find nearest neighbours.
- `personality_engine.py` — maps Big Five trait scores to continuous genre-weight preferences. Returns a sorted genre → weight mapping.
- `embed_books.py` — batch script that generates embeddings (via an external embedding API) for books missing `embedding` values and writes them to the DB (as pgvector).

## Data dependencies / schema expectations

This service queries the Django application's database. It assumes the following tables / columns exist:

- `accounts_personalityprofile` — columns `user_id` (UUID) and the Big Five float scores: `openness`, `conscientiousness`, `extraversion`, `agreeableness`, `neuroticism`.
- `books_book` — columns `book_id` (UUID), `title`, `author`, `description`, `cover_image` and `embedding` (pgvector/vector type). Also expects a join table `books_book_genre` and `books_genre.name` for genre matching.
- `book_circulation_transaction` — used to exclude books the user has already transacted with.

Ensure the database has the `pgvector` extension installed and that `books_book.embedding` uses the vector column type compatible with pgvector.

## Environment variables

The service reads configuration from environment variables (see `recommendation_service/requirements.txt` for runtime deps):

- `DB_HOST` (default: `db`)
- `DB_PORT` (default: `5432`)
- `DB_USER` (default: `library_management`)
- `DB_PASSWORD` (default: `library_management`)
- `DB_NAME` (default: `library_management`)
- `OLLAMA_URL` — used by `embed_books.py` to call the embedding API (default in code: `http://host.containers.internal:11434`).
- `MODEL_NAME` — embedding model name used by the embedder (default in code: `nomic-embed-text`).

Set these variables before running the service or embedding script. Example using a `.env` file (the project already includes `python-dotenv` to load `.env` in the embed script):

```bash
DB_HOST=localhost
DB_PORT=5432
DB_USER=library_management
DB_PASSWORD=secret
DB_NAME=library_management
OLLAMA_URL=http://localhost:11434
MODEL_NAME=nomic-embed-text
```

## API — Examples

1) Recommend by personality

Request

```json
POST /recommend/personality
Content-Type: application/json

{ "user_id": "<user-uuid>" }
```

Response (200)

```json
{
  "status": "success",
  "recommendations": [
    {"book_id": "...", "title": "...", "author": "...", "cover_image": "...", "reason": "..."},
    ...
  ]
}
```

2) Recommend similar books

Request

```json
POST /recommend/similar
Content-Type: application/json

{ "book_id": "<book-uuid>", "limit": 5 }
```

Response (200)

```json
{
  "status": "success",
  "recommendations": [ { "book_id": "...", "title": "...", "author": "..." }, ... ]
}
```

## Running locally

Install dependencies into a Python environment (the repo includes `requirements.txt`):

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r recommendation_service/requirements.txt
```

Start the service with `uvicorn` (bind host/port as needed):

```bash
# from repository root
uvicorn recommendation_service.main:app --host 0.0.0.0 --port 8001 --reload
```

Run the embedding batch script (embeds books that currently have `embedding IS NULL`):

```bash
# ensure env vars and .env are set
python recommendation_service/embed_books.py
```

Notes:
- `embed_books.py` expects an embedding API available at `OLLAMA_URL` and will update the `books_book.embedding` column with a vector literal string accepted by `pgvector` (e.g. `[0.1,0.2,...]`). Adjust `MODEL_NAME` as required.
- The web service (`main.py`) initialises a DB pool on startup and retries until the database is reachable; logs will indicate progress.

## Docker / Deployment

There is a `Dockerfile` in the `recommendation_service/` directory (if present) — you can build an image and run it with environment variables pointing to your production Postgres and embedding provider. If you prefer docker-compose, add a service definition that sets the env vars and exposes the service port.

## Troubleshooting

- Database connection errors: the service retries on startup; verify `DB_HOST`, `DB_PORT` and network/DNS from the container or host.
- Missing embeddings: run `embed_books.py` and confirm `books_book.embedding` is populated. Check `OLLAMA_URL` and `MODEL_NAME` settings.
- pgvector errors: ensure the `pgvector` extension is installed in Postgres and `books_book.embedding` uses the correct vector column type.

## References & literature

- Personality → genre mapping in `personality_engine.py` is grounded in literature (McCrae & Costa, Furnham, Rentfrow & Gosling, Adnan). See inline comments for citations.

