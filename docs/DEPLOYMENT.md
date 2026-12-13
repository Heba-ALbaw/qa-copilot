# Deployment Guide

## Option A — Local development (recommended for portfolio demos)

Follow the local installation steps in the root `README.md`. Run Ollama, FastAPI, and Streamlit as separate local processes. This makes logs easy to inspect and keeps the Python environment straightforward to debug.

## Option B — Docker Compose

Docker Compose starts Ollama, pulls `qwen2.5:3b`, starts the API, and starts Streamlit. The first build/model download can take several minutes depending on network speed and hardware.

```bash
# From the repository root
docker compose up --build -d
```

Open:

- UI: http://localhost:8501
- API docs: http://localhost:8000/docs
- Ollama API: http://localhost:11434

Check logs:

```bash
docker compose logs -f api
docker compose logs -f frontend
docker compose logs -f ollama
```

Stop services:

```bash
docker compose down
```

To also delete persisted volumes (uploaded PDFs, vectors, database, and model files):

```bash
docker compose down -v
```

The first setup pulls the Ollama chat model into the named `ollama_data` volume. Hugging Face model files are cached in `hf_cache`, and the application workspace is persisted in `qa_data`.

## Environment variables

Copy `.env.example` to `.env` and adjust values. For Docker, Compose overrides the Ollama and data paths for container-to-container networking. If you change the Compose model, update both `model-init.command` and `api.OLLAMA_MODEL` in `docker-compose.yml`.

## Production hardening checklist

Before any public deployment:

- Add user authentication and authorization.
- Isolate documents, vectors, chat history, and artifacts per tenant/user.
- Restrict CORS to the deployed frontend origin.
- Add upload malware scanning, MIME verification, decompression/resource limits, and retention policies.
- Add API rate limits and request quotas.
- Store secrets in a managed secret store and use TLS.
- Use a managed relational database and monitored vector service for multi-instance scaling.
- Move PDF indexing and long-running LLM generation to a background job queue with status tracking.
- Add observability for latency, failures, model health, cost/compute usage, and prompt/version changes.
- Add backups and test restoration of SQLite/production database, documents, and Chroma/vector data.
- Add evaluation datasets for groundedness, citation correctness, retrieval recall, and test case quality.

This repository intentionally does not claim that the local setup is production-hardened for public or multi-tenant use.
