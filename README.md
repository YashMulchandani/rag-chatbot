# DocChat: chat with your documents (RAG)

Upload PDFs, text or Markdown files and ask questions about them in plain English. Every answer is grounded in your documents and cites the exact passages it used, so you can check it.

**Stack:** Django + Django REST Framework · React (Vite) · PostgreSQL + pgvector · OpenAI or Ollama (local, free) · Docker

![Chat with cited answers](docs/03-chat.png)

## Features

- **Upload PDF, TXT and Markdown** with drag and drop. Text is extracted page by page, so citations can point to a page number.
- **Smart chunking:** splits on Markdown sections, paragraphs and sentences (not every N characters), with overlap so context isn't lost between chunks.
- **Vector search in PostgreSQL** with pgvector and an HNSW index (cosine distance). No separate vector database to run.
- **Grounded answers with citations:** the model only sees the retrieved passages and must cite them as `[1]`, `[2]`. Citations are clickable and expand to the source text.
- **"I don't know" instead of guessing:** passages below a relevance cutoff are dropped, and off-topic questions get an honest "not found".
- **Follow-up questions:** recent conversation turns are sent along, so "what about the second one?" works.
- **Search all documents or only selected ones.**
- **Three providers behind one interface:**
  - `openai`: hosted models such as `gpt-4o-mini` and `text-embedding-3-small`
  - `ollama`: free local models such as `llama3.2` and `nomic-embed-text`
  - `demo`: offline, no key. Keyword-based, for tests and quick demos (not a real LLM)
- **Tested:** 26 backend tests (API, chunking, providers) against real Postgres + pgvector, run in GitHub Actions on every push.

## How it works

```mermaid
flowchart LR
    subgraph Ingest
        U[Upload file] --> X[Extract text per page]
        X --> C[Chunk by section / paragraph / sentence]
        C --> E[Embed chunks]
        E --> DB[(PostgreSQL + pgvector)]
    end
    subgraph Ask
        Q[Question] --> QE[Embed question]
        QE --> S[Cosine search, top-k + relevance cutoff]
        DB --> S
        S --> P[Prompt with numbered passages + chat history]
        P --> L[LLM]
        L --> A[Answer with citations]
    end
```

## Quick start (Docker)

```bash
git clone https://github.com/YashMulchandani/rag-chatbot.git
cd rag-chatbot
cp .env.example .env          # choose a provider in .env (default: demo)
docker compose up --build
```

Open **http://localhost:8080**, upload `samples/remote-work-handbook.md` and ask *"How many days of paid leave do I get?"*

### Use a real model

**OpenAI:** in `.env` set `LLM_PROVIDER=openai` and `OPENAI_API_KEY=sk-...`

**Ollama (free, runs on your machine):**

```bash
# install from https://ollama.com, then:
ollama pull llama3.2
ollama pull nomic-embed-text
```

Set `LLM_PROVIDER=ollama` in `.env`. Docker reaches Ollama at `host.docker.internal:11434`.

Both use 768-dimension vectors (`EMBEDDING_DIM=768`), so you can switch providers without changing the schema. Re-upload documents after switching, because embeddings from different models aren't comparable.

## Local development (without Docker)

You need Python 3.12+, Node 20+ and PostgreSQL 16 with the pgvector extension.

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL=postgres://postgres:postgres@localhost:5432/ragchat
export LLM_PROVIDER=demo
python manage.py migrate        # also runs CREATE EXTENSION vector
python manage.py runserver

# Frontend (second terminal)
cd frontend
npm install
npm run dev                     # http://localhost:5173, proxies /api to :8000
```

Run the tests:

```bash
cd backend && python -m pytest
```

## API

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/health/` | Status and active provider/models |
| GET | `/api/documents/` | List documents |
| POST | `/api/documents/` | Upload a file (`multipart/form-data`, field `file`) |
| DELETE | `/api/documents/<id>/` | Delete a document and its chunks |
| POST | `/api/chat/` | `{"question": "...", "conversation_id": "...", "document_ids": [1, 2]}` |
| GET | `/api/conversations/<id>/messages/` | Conversation history |

Example response from `/api/chat/`:

```json
{
  "conversation_id": "6f1c...",
  "message": {
    "role": "assistant",
    "content": "Employees get 24 days of paid leave per year [1]. Up to 5 unused days carry over [1].",
    "sources": [
      {"n": 1, "document": "remote-work-handbook.md", "page": null, "score": 0.81, "cited": true, "snippet": "## Leave policy ..."}
    ]
  }
}
```

## Project structure

```
backend/
  config/                 Django settings (all config from environment variables)
  rag/
    models.py             Document, Chunk (pgvector + HNSW index), Conversation, Message
    services/
      extract.py          PDF / text extraction, page by page
      chunking.py         Section-, paragraph- and sentence-aware chunking with overlap
      providers.py        OpenAI, Ollama and offline demo providers
      ingest.py           File -> chunks -> embeddings -> database
      answer.py           Retrieval, prompt building, citation parsing
    views.py, urls.py     REST API
    tests/                pytest suite (runs against Postgres + pgvector)
frontend/
  src/components/         Sidebar (upload, documents), ChatPanel, Message (citations)
docker-compose.yml        pgvector + backend + frontend (nginx)
```

## Design notes

- **Why pgvector instead of a vector database?** One database for documents, chunks, chats and vectors keeps the system simple to run and back up, and pgvector's HNSW index is fast enough for hundreds of thousands of chunks.
- **Why chunk on structure?** Chunks that follow headings and paragraphs read well on their own. That improves retrieval and makes citations meaningful to the reader.
- **Why a relevance cutoff?** Without it, top-k always returns *something*, and the model will try to answer off-topic questions from unrelated text.
- **Limits:** ingestion runs in the request (fine for documents up to a few hundred pages). For large volumes, move it to a background worker such as Celery or RQ. Scanned PDFs need OCR first.

## License

MIT
