# AI PDF Summarizer (FastAPI + React + RAG)

A full-stack PDF summarizer and Q&A app built with:
- Frontend: React + Vite + Axios
- Backend: FastAPI (synchronous request handling)
- Database: MongoDB Atlas
- Vector store: FAISS
- AI: OpenAI (optional) with local sentence-transformers embeddings

This project uses **zero Celery** and **zero Redis**.

## Features

- Upload PDF and index it for retrieval
- Generate full-document summary
- Ask grounded questions over the uploaded document (RAG)
- Store metadata, summaries, and query logs in MongoDB

## Project Structure

- backend/app/main.py: FastAPI app setup and startup hooks
- backend/app/routes/pdf_routes.py: /upload, /summarize, /ask endpoints
- backend/app/services/pdf_service.py: PDF validation, text extraction, cleaning, chunking
- backend/app/services/embedding_service.py: embedding generation, FAISS index save/load/search
- backend/app/services/summary_service.py: summary generation (OpenAI with fallback)
- backend/app/services/rag_service.py: retrieval + answer generation
- backend/app/db/mongo.py: MongoDB connection and indexes
- frontend/src/App.jsx: upload, summarize, and ask UI flow
- frontend/src/services/api.js: frontend API client

## Backend Setup

1. Create and activate a Python virtual environment.
2. Install dependencies:
   - `cd backend`
   - `pip install -r requirements.txt`
3. Configure environment:
   - Copy `backend/.env.example` to `backend/.env`
   - Set `MONGO_URI` (e.g. `mongodb://localhost:27017` for local MongoDB)
   - Set `OPENAI_API_KEY` if you want LLM-generated responses
   - Optionally set `API_KEY` to enforce `x-api-key` on requests
   - Optionally set `PRELOAD_EMBEDDING_MODEL=true` to warm the embedder on startup
4. Run server:
   - `python -m uvicorn app.main:app --reload`

For Windows with venv, prefer:
- `d:/alumini/.venv/Scripts/python.exe -m uvicorn app.main:app --app-dir d:/alumini/backend --reload`

## Frontend Setup

1. Install dependencies:
   - `cd frontend`
   - `npm install`
2. Configure frontend env:
   - Copy `frontend/.env.example` to `frontend/.env`
   - Set `VITE_API_KEY` only if backend `API_KEY` is configured
3. Start app:
   - `npm run dev`

## API Contract

### POST /upload

- Content-Type: multipart/form-data
- Field: `file` (PDF)
- Response:

```json
{
  "document_id": "67e4f4d72a43c8d11d4f2112"
}
```

### POST /summarize

- Body:

```json
{
  "document_id": "67e4f4d72a43c8d11d4f2112"
}
```

- Response:

```json
{
  "summary": "..."
}
```

### POST /ask

- Body:

```json
{
  "document_id": "67e4f4d72a43c8d11d4f2112",
  "question": "What are the main findings?"
}
```

- Response:

```json
{
  "answer": "..."
}
```

## Notes

- If `OPENAI_API_KEY` is not set, the app still works with fallback summary/answer generation.
- Uploaded PDFs and FAISS artifacts are stored under backend uploads directories.
- `.env` files are intentionally gitignored to avoid leaking secrets.
