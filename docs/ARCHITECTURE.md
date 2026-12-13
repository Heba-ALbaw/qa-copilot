# QA Copilot — Architecture Notes

## Component boundaries

### Streamlit frontend

The frontend is intentionally a presentation layer. It renders workspace navigation, dashboard cards, Plotly charts, document upload controls, chat history, generated artifact tables, and downloads. All AI work and data persistence are delegated to FastAPI through `frontend/api_client.py`.

### FastAPI application

`backend/app/main.py` owns HTTP routes, input validation, service orchestration, event recording, and health checks. Domain work is delegated to service modules so the LLM, RAG pipeline, PDF ingestion, analytics, and exporters can be tested and changed independently.

### Document ingestion

- PyPDF extracts text page-by-page.
- Each page becomes a LangChain `Document` with `source`, `page`, and `document_id` metadata.
- `RecursiveCharacterTextSplitter` creates overlapping text chunks.
- `HuggingFaceEmbeddings` uses `sentence-transformers/all-MiniLM-L6-v2` and normalized vectors.
- Chroma persists the embeddings and metadata. Deleting a source document also deletes vectors filtered by `document_id`.

### Retrieval and generation

Chat Q&A classifies exact stand-alone greetings before vector search. A non-social question is embedded and matched against the collection. Chunks under the configurable relevance threshold are excluded. The LLM receives a strict system instruction plus the question and source-labelled excerpts. The response object separately carries source metadata and supporting text so the UI can present citations without relying only on the model's prose.

Artifact generation shares the same retriever and local model, but uses one specialized prompt per artifact type. The service asks for JSON, parses common Markdown-fenced responses, normalizes fields, persists the artifact, and returns the source references used during generation.

### Persistence

SQLite stores document metadata, artifact payloads, and usage events. Chroma stores vector data. Uploaded PDFs are stored separately. Keeping these concerns separate allows the metadata database and vector index to be backed up and migrated independently.

## Mermaid component diagram

```mermaid
flowchart LR
  subgraph Frontend
    ST[Streamlit pages]
    AC[API client]
    ST --> AC
  end
  subgraph Backend
    API[FastAPI routes]
    DOC[Document service]
    RAG[RAG service]
    GEN[Artifact service]
    ANA[Analytics service]
    EXP[Export service]
    API --> DOC
    API --> RAG
    API --> GEN
    API --> ANA
    API --> EXP
  end
  subgraph Storage
    PDF[(PDF files)]
    CH[(Chroma vectors)]
    SQL[(SQLite)]
  end
  subgraph AI
    HF[Sentence Transformers]
    OL[Ollama / Qwen2.5]
  end
  AC --> API
  DOC --> PDF
  DOC --> HF
  DOC --> CH
  RAG --> HF
  RAG --> CH
  RAG --> OL
  GEN --> CH
  GEN --> OL
  API --> SQL
  ANA --> SQL
  GEN --> SQL
```

## Reliability considerations

- PDF upload validation checks extension, PDF signature, size, and extractable text.
- Duplicate PDFs are detected by SHA-256 and are not indexed twice.
- Source page and document metadata are retained through chunking.
- LLM prompts treat document content as untrusted input and ask the model not to infer unspecified details.
- Greeting classification is deterministic and runs before retrieval.
- API errors are surfaced to the UI instead of being silently swallowed.
- The default SQLite deployment is single-user/local. Multi-user concurrency and authentication need a production data layer and isolation strategy.

## Analytics interpretation

Document counts for requirements and user stories use text heuristics. Generated artifacts are persisted and counted exactly as records/items. Requirement coverage is not inferred from totals: a future coverage implementation must persist requirement IDs and traceability links to generated/executed test cases.
