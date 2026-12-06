<img src=".github/brand/header.svg" width="100%" alt="Hacking Library RAG · a Blackrose Corporation product" />

# Hacking Library RAG

<img src="static/images/logo.png" width="120" align="right" alt="Hacking Library RAG logo" />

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
<div align="center">

<img src=".github/brand/logo.svg" width="380" alt="Blackrose Corporation" />

**A Blackrose Corporation product** · founded and led by **Blackrose**, founder &amp; CEO · [github.com/alicetech-dev](https://github.com/alicetech-dev)<br>
<sub>Un producto de Blackrose Corporation · fundada y dirigida por Blackrose, fundadora y CEO</sub>

</div>
