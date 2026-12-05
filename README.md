# Hacking Library RAG

A self-hosted **RAG library for cybersecurity documents**: upload PDFs (books, cheatsheets, CTF write-ups), search them semantically, and chat with an LLM that answers from your own library, with sources.

## Features

- **FastAPI** backend with accounts: registration, email verification (Resend), password reset, JWT login.
- **Ingestion pipeline:** PDF → text (PyMuPDF) → chunking (LangChain text splitters) → **local embeddings** (sentence-transformers) → **Qdrant**. Runs as a background task with progress polling, batched upserts and retries.
- **Semantic search + answer generation** through a pluggable LLM worker (`WORKER_URL`, any OpenAI-style endpoint).
- **Conversations** saved per user (SQLite / SQLModel).
- Web UI with Markdown rendering, syntax highlighting, dark/light themes, export of answers.
- Download documents back as PDF or as Markdown.

```
PDF ─▶ PyMuPDF ─▶ chunks ─▶ local embeddings ─▶ Qdrant
question ─▶ embedding ─▶ top-k chunks ─▶ LLM worker ─▶ answer + sources
```

## Run

```bash
docker run -p 6333:6333 qdrant/qdrant
pip install -r requirements.txt
cp .env.example .env   # fill in your values
uvicorn main:app --reload
```

![Embedding benchmark](benchmark_speed.png)

---
Made by [alicetech-dev](https://github.com/alicetech-dev).
