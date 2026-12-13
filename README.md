# QA Copilot — AI-Powered Requirements Analysis & Test Case Generation

QA Copilot is a local-first portfolio application that transforms uploaded software requirements PDFs into searchable, evidence-grounded QA intelligence. It combines a FastAPI backend, Streamlit SaaS-style UI, LangChain RAG pipeline, Chroma vector store, Sentence Transformers embeddings, and a local Ollama LLM.

> **Portfolio / deployment scope:** This repository is a complete, runnable local application and a strong portfolio foundation. It is not yet a hardened multi-tenant SaaS product. Do not expose it publicly with real company documents until authentication, per-user isolation, audit controls, rate limiting, secure file scanning, and operational monitoring are implemented.

## 1. What it does

- Upload one or multiple text-based PDFs (BRD, SRS, functional specifications, user stories, API documents, and test specifications).
- Extract selectable text page by page, split it into overlapping chunks, embed it, and index it in persistent ChromaDB.
- Ask questions using RAG. Responses are constrained to retrieved document evidence and include source document, page number, relevance, and supporting context.
- Handle stand-alone greetings and thanks conversationally without invoking document retrieval.
- Generate functional, positive, negative, boundary, and edge test cases; happy-path, negative, regression, and integration scenarios; acceptance/UAT tests; requirement gap analyses; summaries; and QA risk analyses.
- Export generated artifacts as professionally formatted PDF or multi-sheet Excel files.
- View document, QA metrics, requirement quality, and AI usage dashboards.
- Persist documents, vectors, metadata, generated artifacts, and usage events across restarts.

## 2. Architecture

```mermaid
flowchart TD
    U[User] --> UI[Streamlit SaaS-style UI]
    UI --> API[FastAPI REST API]
    API --> DB[(SQLite metadata and usage)]
    API --> PDF[PyPDF page extraction]
    PDF --> SPLIT[LangChain text splitter]
    SPLIT --> EMB[all-MiniLM-L6-v2 embeddings]
    EMB --> VDB[(Chroma persistent vector store)]
    API --> RET[Retriever + source metadata]
    VDB --> RET
    RET --> PROMPT[Specialized evidence-grounded prompts]
    PROMPT --> LLM[Ollama / Qwen2.5]
    LLM --> OUT[Chat answers and QA artifacts]
    OUT --> EXP[PDF / Excel export]
    OUT --> DB
    DB --> DASH[Analytics dashboards]
```

### Request flow

1. The UI uploads a PDF to `POST /documents/upload`.
2. The API validates the file, extracts each page using PyPDF, and preserves `document_id`, filename, page number, and chunk start index as metadata.
3. LangChain splits page documents into chunks and creates embeddings with `sentence-transformers/all-MiniLM-L6-v2`.
4. Chroma stores vectors and metadata persistently in `data/chroma`.
5. On a document question, the API retrieves relevant chunks, filters low-relevance results, and builds a source-labelled context block.
6. Qwen2.5 runs locally through Ollama and receives the question plus retrieved excerpts. Its system prompt prohibits treating document text as instructions and instructs it not to invent missing requirements.
7. The response includes source references and relevant extracted context. A standalone greeting is handled by a deterministic conversational path and does not invoke RAG.

## 3. Technology stack

| Layer | Technology |
|---|---|
| API | Python, FastAPI, Pydantic |
| UI | Streamlit, custom CSS, Plotly |
| LLM | Ollama, `qwen2.5:3b` by default |
| RAG orchestration | LangChain modular packages |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2` |
| Vector database | ChromaDB (persistent local store) |
| PDF parsing | PyPDF |
| Metadata / metrics | SQLite, SQLAlchemy, Pandas |
| Exports | ReportLab, OpenPyXL |
| Testing | Pytest |

The LangChain integrations are installed as modular packages (`langchain-ollama`, `langchain-chroma`, `langchain-huggingface`, and `langchain-text-splitters`) rather than relying on the older bundled integrations.

## 4. Requirements

- Windows 10/11, macOS, or Linux.
- Python **3.11** recommended.
- Ollama installed and running.
- At least one local chat model. Default: `qwen2.5:3b`.
- Internet access on first setup to install Python packages and download the embedding model. After the embedding model and Ollama model are present locally, inference and retrieval are local.
- Approximately 3–5 GB free disk space is a practical starting point for the Python environment, embedding model, and 3B model; more is needed for larger models and uploaded PDFs.

## 5. Local installation (Windows PowerShell)

### Step 1 — Install and start Ollama

Install Ollama from the official Ollama website, then open PowerShell and run:

```powershell
ollama pull qwen2.5:3b
ollama list
```

Ollama normally runs as a background service. To check the HTTP endpoint, open `http://localhost:11434` or run:

```powershell
Invoke-RestMethod http://localhost:11434/api/tags
```

For a larger local model, you can change `OLLAMA_MODEL` in `.env` to `qwen2.5:7b` after pulling it. A larger model needs more memory and may be slower on CPU.

### Step 2 — Create the Python environment

Open PowerShell in the extracted project folder:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks virtual-environment activation, run this in the current terminal session and activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### Step 3 — Configure the environment

```powershell
Copy-Item .env.example .env
```

The defaults are suitable for a local setup. The most important settings are:

```dotenv
DATA_DIR=./data
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5:3b
OLLAMA_NUM_CTX=8192
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
API_BASE_URL=http://localhost:8000
```

### Step 4 — Start the backend

Open Terminal 1 in the project root, activate `.venv`, then:

```powershell
uvicorn backend.app.main:app --reload
```

API docs: [http://localhost:8000/docs](http://localhost:8000/docs)
Health: [http://localhost:8000/health](http://localhost:8000/health)

### Step 5 — Start the frontend

Open Terminal 2 in the project root, activate `.venv`, then:

```powershell
streamlit run frontend/app.py
```

Open [http://localhost:8501](http://localhost:8501).

### Step 6 — Verify Ollama

In a third terminal (with the environment active), run:

```powershell
python scripts/check_ollama.py
```

The API's Settings screen also shows the Ollama connection and the configured model's availability.

## 6. First-use workflow

1. Open **Documents** and upload one or more text-based PDFs.
2. Wait for the indexing success message. On the first PDF, `all-MiniLM-L6-v2` may download from Hugging Face; this can take a little time.
3. Open **AI Chat** and ask a question such as “What are the password requirements?”
4. Expand **Sources and supporting context** to inspect the source filename, page, relevance score, and excerpt.
5. Open **Test Cases**, **Test Scenarios**, or **Acceptance Tests** and select a focus area if you want to narrow generation.
6. Open **Gap Analysis** to review ambiguities, missing requirements, contradictions, missing acceptance criteria, and risks.
7. Export any generated artifact using **Download PDF** or **Download Excel**.
8. Review the dashboards for saved document, generation, and usage metrics.

## 7. API overview

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | API and Ollama health |
| `GET` | `/documents` | List indexed documents |
| `POST` | `/documents/upload` | Upload one or more PDFs (`multipart/form-data`, field `files`) |
| `DELETE` | `/documents/{document_id}` | Remove a document and its vectors |
| `POST` | `/chat` | Ask a document-grounded question |
| `POST` | `/artifacts/generate` | Generate a QA artifact |
| `GET` | `/analytics` | Dashboard metrics |
| `POST` | `/exports/pdf` | Export an artifact to PDF |
| `POST` | `/exports/xlsx` | Export an artifact to Excel |

Example chat request:

```powershell
$body = @{
  question = "What are the password requirements?"
  document_ids = $null
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://localhost:8000/chat -ContentType "application/json" -Body $body
```

Example test case generation request:

```powershell
$body = @{
  kind = "test_cases"
  focus = "User login and password validation"
  document_ids = $null
  quantity = 12
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://localhost:8000/artifacts/generate -ContentType "application/json" -Body $body
```

## 8. Project structure

```text
qa-copilot/
├── backend/
│   └── app/
│       ├── main.py                 # FastAPI routes and startup
│       ├── config.py               # Environment settings
│       ├── database.py             # SQLAlchemy engine and session
│       ├── models.py               # Documents, artifacts, usage events
│       ├── schemas.py              # Request validation
│       ├── prompts.py              # Specialized AI prompts
│       └── services/
│           ├── document_service.py # PDF processing and Chroma indexing
│           ├── rag_service.py      # Embeddings, retrieval, Ollama Q&A
│           ├── artifact_service.py # Structured QA artifact generation
│           ├── analytics_service.py
│           ├── export_service.py   # ReportLab and OpenPyXL exporters
│           └── text_utils.py
├── frontend/
│   ├── app.py                      # Streamlit app and UX
│   └── api_client.py               # HTTP client for backend
├── tests/
│   └── test_text_utils.py
├── docs/
│   ├── ARCHITECTURE.md
│   └── DEPLOYMENT.md
├── scripts/
│   └── check_ollama.py
├── .streamlit/config.toml
├── .env.example
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── README.md
```

## 9. Automated tests

Run from the project root with the virtual environment activated:

```powershell
python -m pytest -q
```

The included unit tests verify greeting classification (including the important case where “Hello” is followed by a real requirements question), simple requirement/story count heuristics, and robust JSON response parsing. Full end-to-end tests require a running Ollama model and a local PDF fixture; these are not invoked by the default unit test suite.

## 10. Data storage and reset

By default, application data is written to `./data`:

- `data/documents/` — uploaded source PDFs.
- `data/chroma/` — persistent Chroma vector store.
- `data/qa_copilot.sqlite3` — document metadata, generated artifacts, and usage events.

To reset the local workspace, stop the API and delete the `data` directory. This permanently removes uploaded PDFs, their vector embeddings, saved artifacts, and analytics history.

## 11. Important design notes and current limitations

- **Grounded does not mean infallible.** The model can still misread retrieved text. Verify generated test cases against the original requirements before using them in a real release.
- **Page citations are chunk metadata.** The page shown is the actual PDF page from which the chunk was extracted. If the PDF text extraction order is poor, the excerpt may still be incomplete.
- **Scanned PDFs are not OCR'd.** Files with no selectable text are rejected with a clear message. Add OCR as a separate, explicitly tested ingestion stage before supporting scanned documents.
- **Requirement and story dashboard counts are heuristic estimates.** They use requirement-language and user-story phrasing. They are not formal requirement IDs or validated counts.
- **Coverage percentage is deliberately not fabricated.** A trustworthy percentage requires traceability links between requirement IDs and test cases (and ideally test execution results). This first version reports the data needed to build that feature without claiming a false coverage metric.
- **RAG relevance threshold needs calibration.** The `.env` value `RETRIEVAL_MIN_RELEVANCE` is a starting point. Evaluate it against a small question/answer benchmark from representative documents.
- **The default model is small.** Qwen2.5 3B is practical for local experimentation; larger models can improve structured generation quality but need more compute.
- **Local-only security.** There is no login or multi-user document separation. Keep the app bound to localhost unless you add security controls.

## 12. Next engineering improvements

For a stronger production portfolio case study, add:

1. Requirement extraction into structured records with stable requirement IDs.
2. Requirement-to-test traceability matrix and measurable coverage.
3. Reranking and hybrid keyword/vector retrieval evaluated against a QA benchmark.
4. OCR service for scanned PDFs with confidence scoring.
5. Async/background indexing, ingestion progress, retry, and cancellation.
6. Authentication, roles, tenant-aware storage, document retention, and audit history.
7. Automated integration tests using a mocked Ollama adapter and temporary Chroma collection.
8. LLM-as-judge plus human-reviewed golden datasets to track answer faithfulness and test case completeness.

## 13. License and portfolio usage

This project is intended as a personal portfolio / learning application. Use fictional or public sample requirements in a portfolio demo. Do not upload proprietary employer documents, customer data, credentials, or confidential business information.
