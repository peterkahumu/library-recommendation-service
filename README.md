# Recommendation Service

> A FastAPI microservice that delivers **personality-based** and **similarity-based** book recommendations for the [Library Management System](https://github.com/peterkahumu/Library-Management). It maps Big Five personality traits to genre preferences and uses pgvector embeddings to find similar books.

[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green?style=flat-square)](https://github.com/peterkahumu/Library-Management/blob/main/LICENSE)

---

## Table of Contents

- [Why This Service?](#why-this-service)
- [How It Works](#how-it-works)
- [Architecture Overview](#architecture-overview)
- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
  - [Full-Stack (Docker Compose)](#full-stack-docker-compose)
  - [Local Development (No Docker)](#local-development-no-docker)
- [Environment Variables](#environment-variables)
- [API Reference](#api-reference)
- [Personality Engine](#personality-engine)
- [Embedding Books](#embedding-books)
- [Data Dependencies](#data-dependencies)
- [Tech Stack](#tech-stack)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)
- [Related Repositories](#related-repositories)
- [License](#license)

---

## Why This Service?

Traditional library systems recommend books based on popularity or manual curation. This service takes a **behavioral approach** — it uses a student's Big Five personality profile to compute weighted genre preferences, then surfaces books that psychologically match the reader.

It also provides **vector similarity search**, enabling "find more books like this one" functionality powered by `pgvector` embeddings.

By running as a separate microservice, the recommendation engine can evolve independently — new models, embeddings, or algorithms can be swapped in without modifying the Django application.

---

## How It Works

### Personality-Based Recommendations

```
┌──────────────┐     POST /recommend/personality     ┌──────────────────┐
│  Django App  │ ──────────────────────────────────► │  This Service    │
│  (Dashboard) │ ◄──── JSON response ─────────────── │  :8002           │
│  :8000       │                                     └────────┬─────────┘
└──────────────┘                                              │
                                                     ┌────────▼─────────┐
                                                     │  PostgreSQL      │
                                                     │  (shared DB)     │
                                                     │  + pgvector      │
                                                     └──────────────────┘
```

1. The student dashboard sends the student's `user_id` to `/recommend/personality`.
2. The service looks up the student's Big Five personality scores from the database.
3. The **personality engine** computes continuous genre weights based on research-backed trait-to-genre associations.
4. Books matching the top-weighted genres are returned, excluding books the student has already borrowed.

### Similarity-Based Recommendations

1. The Django app sends a `book_id` to `/recommend/similar`.
2. The service retrieves the book's embedding vector from the database.
3. A pgvector nearest-neighbour query finds the most similar books by embedding distance.
4. The top results are returned.

---

## Architecture Overview

This service runs as an independent microservice within the broader Library Management platform. It shares the Django application's PostgreSQL database (read-only queries). Each service lives in its own repository and can be orchestrated together with a shared `docker-compose.yml` (see [Full-Stack setup](#full-stack-docker-compose)).

```
library-platform/                    # local project directory you create
├── library-management/              # Django app (consumes this service)
├── library-chatbot-service/         # LibraBot chatbot
├── recommendation_service/          ← you are here
│   ├── main.py                      # FastAPI application and endpoints
│   ├── db.py                        # Async database pool and queries
│   ├── personality_engine.py        # Big Five → genre weight mapping
│   ├── embed_books.py               # Batch script to generate book embeddings
│   ├── Dockerfile                   # Container image definition
│   ├── requirements.txt             # Python dependencies
│   └── README.md                    # This file
└── docker-compose.yml               # Full-stack orchestration (you create this)
```

---

## Prerequisites

| Requirement | Version | Notes |
|-------------|---------|-------|
| Python | 3.11+ | Required for local development |
| PostgreSQL | 12+ | With `pgvector` extension installed |
| Docker & Docker Compose | Latest stable | Required for containerized setup |
| Ollama (optional) | Any recent | Required only for generating embeddings via `embed_books.py` |

> **Note:** This service requires access to the Django application's PostgreSQL database. It reads from several tables (see [Data Dependencies](#data-dependencies)).

---

## Quick Start

### Full-Stack (Docker Compose)

The recommended way to run this service is alongside the full platform. Clone all three repositories side-by-side and create a root `docker-compose.yml`.

1. **Create a project directory and clone all three repositories:**

   ```bash
   mkdir library-platform && cd library-platform

   git clone https://github.com/peterkahumu/Library-Management.git library-management
   git clone https://github.com/peterkahumu/library-chatbot-service.git library-chatbot-service
   git clone https://github.com/peterkahumu/library-recommendation-service.git recommendation_service
   ```

2. **Create the root `docker-compose.yml`** in `library-platform/`. Expand the block below and save the contents:

   <details>
   <summary><strong>Root <code>docker-compose.yml</code></strong> (click to expand)</summary>

   ```yaml
   services:
     app:
       build: ./library-management
       image: app
       command: bash -c "./wait-for-it.sh db:5432 -t 60 -- python manage.py migrate && python manage.py collectstatic --noinput && python manage.py runserver 0.0.0.0:8000"
       volumes:
         - ./library-management:/app
       env_file:
         - ./library-management/.env
       depends_on:
         - db
         - redis
       ports:
         - "8000:8000"

     ai_service:
       build: ./library-chatbot-service
       image: ai_services
       volumes:
         - ./library-chatbot-service:/app
       ports:
         - "8001:8000"
       env_file:
         - ./library-chatbot-service/.env

     recommendation_service:
       build: ./recommendation_service
       image: recommendation_service
       volumes:
         - ./recommendation_service:/app
       ports:
         - "8002:8000"
       env_file:
         - ./library-management/.env
       depends_on:
         - db

     db:
       image: pgvector/pgvector:pg16
       volumes:
         - postgres_data:/var/lib/postgresql/data
       env_file:
         - ./library-management/.env
       environment:
         - POSTGRES_DB=${DB_NAME:-library_management}
         - POSTGRES_USER=${DB_USER:-library_management}
         - POSTGRES_PASSWORD=${DB_PASSWORD:-library_management}

     redis:
       image: redis:7-alpine
       ports:
         - "6379:6379"

   volumes:
     postgres_data:
   ```

   </details>

3. **Create the required `.env` files:**

   ```bash
   cp library-management/.env_example library-management/.env
   # Edit library-management/.env (set DB_HOST=db and REDIS_URL=redis://redis:6379)

   cp library-chatbot-service/.env_example library-chatbot-service/.env
   # Edit library-chatbot-service/.env — set OPENAI_API_KEY
   ```

4. **Start all services:**

   ```bash
   docker compose up --build
   ```

5. The recommendation service is available at `http://localhost:8002`.

This starts all services:

| Service | Description | Host Port |
|---------|-------------|-----------|
| `app` | Django web application | **8000** |
| `ai_service` | LibraBot chatbot | **8001** |
| `recommendation_service` | Book recommendations (this service) | **8002** |
| `db` | PostgreSQL with pgvector | — |
| `redis` | Redis cache | **6379** |

> For more details on Django-side configuration, see the [Library Management README](https://github.com/peterkahumu/Library-Management#full-stack-docker-compose).

### Local Development (No Docker)

1. Ensure PostgreSQL is running with the `pgvector` extension and the Django application's database schema is in place (run Django migrations first).

2. Create and activate a virtual environment:

   ```bash
   cd recommendation_service
   python -m venv .venv
   source .venv/bin/activate   # Linux/macOS
   # .venv\Scripts\activate    # Windows
   ```

3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. Configure environment variables (create a `.env` file or export them):

   ```bash
   export DB_HOST=localhost
   export DB_PORT=5432
   export DB_USER=library_management
   export DB_PASSWORD=your_password
   export DB_NAME=library_management
   ```

5. Start the service:

   ```bash
   uvicorn main:app --host 0.0.0.0 --port 8002 --reload
   ```

6. The service is available at `http://localhost:8002`.

---

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `DB_HOST` | Yes | `db` | PostgreSQL hostname |
| `DB_PORT` | No | `5432` | PostgreSQL port |
| `DB_USER` | Yes | `library_management` | PostgreSQL user |
| `DB_PASSWORD` | Yes | `library_management` | PostgreSQL password |
| `DB_NAME` | Yes | `library_management` | PostgreSQL database name |
| `OLLAMA_URL` | No | `http://host.containers.internal:11434` | Embedding API URL (used by `embed_books.py` only) |
| `MODEL_NAME` | No | `nomic-embed-text` | Embedding model name (used by `embed_books.py` only) |

> **Tip:** In Docker Compose, this service reads from `library-management/.env` since it shares the same database credentials as the Django app.

---

## API Reference

### `GET /health`

Liveness probe.

**Response** `200 OK`:

```json
{ "status": "healthy" }
```

---

### `POST /recommend/personality`

Recommend books based on a user's Big Five personality profile.

**Request body:**

```json
{ "user_id": "<user-uuid>" }
```

**Response** `200 OK`:

```json
{
  "status": "success",
  "recommendations": [
    {
      "book_id": "...",
      "title": "...",
      "author": "...",
      "cover_image": "...",
      "reason": "Based on your personality profile, you may enjoy Literary fiction."
    }
  ]
}
```

**Error** `500`:

```json
{ "detail": "Error message describing what went wrong" }
```

---

### `POST /recommend/similar`

Recommend books similar to a given book using vector embeddings.

**Request body:**

```json
{
  "book_id": "<book-uuid>",
  "limit": 5
}
```

**Response** `200 OK`:

```json
{
  "status": "success",
  "recommendations": [
    {
      "book_id": "...",
      "title": "...",
      "author": "..."
    }
  ]
}
```

> The `limit` field is optional and defaults to `5`.

---

## Personality Engine

The personality engine (`personality_engine.py`) maps Big Five personality trait scores to book genre preferences using a **continuous weighted approach** grounded in academic research.

### How It Works

1. Each of the five traits (Openness, Conscientiousness, Extraversion, Agreeableness, Neuroticism) maps to a set of genres with an association strength.
2. Extraversion is bipolar — high scores favour Adventure/Biography/Travel; low scores favour Fantasy/Sci-Fi/Mystery/Poetry.
3. For each genre, the weight is computed as: `Σ (trait_score × association_strength)` across all contributing traits.
4. The top-weighted genres drive the book query.

### Key Trait-Genre Associations

| Trait | Top Genres | Key Literature |
|-------|-----------|---------------|
| **Openness** | Literary, Philosophy, Science | Rentfrow & Gosling (2003) |
| **Conscientiousness** | Business, Self-help, History | Furnham (2013) |
| **Extraversion** | Adventure, Travel, Biography | McCrae & Costa (2003) |
| **Introversion** (low extraversion) | Fantasy, Sci-Fi, Mystery | McCrae & Costa (2003) |
| **Agreeableness** | Romance, Drama, Literary | Adnan (2020) |
| **Neuroticism** | Self-help, Spirituality, Mystery | Simchon et al. (2023) |

> See inline comments in `personality_engine.py` for full citations including Buljan & Mlačić (2024).

---

## Embedding Books

The `embed_books.py` script generates vector embeddings for books that currently have `embedding IS NULL` in the database.

```bash
# Set the required environment variables
export OLLAMA_URL=http://localhost:11434
export MODEL_NAME=nomic-embed-text

# Run the embedding script
python embed_books.py
```

**How it works:**

1. Queries the database for books with missing embeddings.
2. Sends each book's text (title + description) to the Ollama embedding API.
3. Writes the resulting 768-dimensional vector back to the `books_book.embedding` column as a pgvector literal.

> **Prerequisite:** You need an embedding provider running at `OLLAMA_URL` with the model specified by `MODEL_NAME` available. [Ollama](https://ollama.ai/) with `nomic-embed-text` is the default configuration.

---

## Data Dependencies

This service reads from the Django application's database. It expects the following tables and columns:

| Table | Key Columns | Purpose |
|-------|-------------|---------|
| `accounts_personalityprofile` | `user_id` (UUID), `openness`, `conscientiousness`, `extraversion`, `agreeableness`, `neuroticism` (floats) | Personality scores for genre weight computation |
| `books_book` | `book_id` (UUID), `title`, `author`, `description`, `cover_image`, `embedding` (vector) | Book catalogue and similarity embeddings |
| `books_book_genre` + `books_genre` | `genre.name` | Genre labels for personality-based filtering |
| `book_circulation_transaction` | `user_id`, `book_id` | Excludes already-borrowed books from recommendations |

> Ensure the PostgreSQL database has the `pgvector` extension installed and that `books_book.embedding` uses the vector column type.

---

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Framework | FastAPI 0.115 |
| Server | Uvicorn 0.34 |
| Database | asyncpg (async PostgreSQL driver) |
| Vector Search | pgvector 0.3.6 |
| Validation | Pydantic v2 |
| Embeddings | Ollama + `nomic-embed-text` (768-dim) |
| Container | Python 3.11-slim |

---

## Troubleshooting

| Problem | Cause | Solution |
|---------|-------|----------|
| Database connection errors on startup | PostgreSQL not reachable | Verify `DB_HOST`, `DB_PORT`, and network connectivity; the service retries on startup |
| Empty recommendations from `/recommend/personality` | User has no personality profile | Ensure the user has a record in `accounts_personalityprofile` |
| Empty recommendations from `/recommend/similar` | Book has no embedding | Run `embed_books.py` and verify `books_book.embedding` is populated |
| pgvector errors | Extension not installed | Run `CREATE EXTENSION IF NOT EXISTS vector;` in your PostgreSQL database |
| `embed_books.py` fails | Ollama not running or model not available | Start Ollama and pull the model: `ollama pull nomic-embed-text` |
| Recommendations exclude too many books | User has transacted with most matching books | This is by design — the service excludes previously borrowed books |

---

## Contributing

1. Fork this repository.
2. Create a feature branch: `git checkout -b feature/your-feature-name`.
3. Install dependencies and run the service locally (see [Local Development](#local-development-no-docker)).
4. Submit a pull request with a clear description of your changes.

---

## Related Repositories

| Repository | Description |
|-----------|-------------|
| [Library Management (Django App)](https://github.com/peterkahumu/Library-Management) | The main web application that consumes this recommendation service |
| [LibraBot Chatbot Service](https://github.com/peterkahumu/library-chatbot-service) | AI chatbot microservice powering the LibraBot widget |

---

## License

This project is licensed under the [MIT License](https://github.com/peterkahumu/Library-Management/blob/main/LICENSE).

Copyright © 2026 Peter Muhumuki.
