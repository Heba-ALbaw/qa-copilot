import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from time import perf_counter
from typing import Annotated

import requests
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.database import get_db, init_db
from backend.app.models import UsageEvent
from backend.app.schemas import ChatRequest, ExportRequest, GenerateRequest
from backend.app.services.analytics_service import build_analytics
from backend.app.services.artifact_service import ARTIFACT_LABELS, generate_artifact
from backend.app.services.document_service import delete_document, list_documents, process_pdf
from backend.app.services.export_service import create_excel, create_pdf
from backend.app.services.rag_service import ask_documents
from backend.app.services.text_utils import is_small_talk


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="QA Copilot API",
    description="Local-first RAG assistant for requirements analysis and QA artifact generation.",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


def _record_usage(db: Session, event_type: str, processing_ms: int, retrieved_chunks: int = 0) -> None:
    db.add(UsageEvent(
        id=str(uuid.uuid4()),
        event_type=event_type,
        processing_ms=max(0, processing_ms),
        retrieved_chunks=max(0, retrieved_chunks),
        created_at=datetime.now(timezone.utc),
    ))
    db.commit()


@app.get("/health")
def health() -> dict:
    ollama_ok = False
    available_models: list[str] = []
    detail = None
    try:
        response = requests.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags", timeout=2.5)
        response.raise_for_status()
        available_models = [item.get("name", "") for item in response.json().get("models", [])]
        ollama_ok = True
    except requests.RequestException as exc:
        detail = str(exc)
    return {
        "status": "ok",
        "app": settings.app_name,
        "ollama_available": ollama_ok,
        "configured_model": settings.ollama_model,
        "configured_model_available": any(
            name == settings.ollama_model
            or (":" not in settings.ollama_model and name.split(":")[0] == settings.ollama_model)
            for name in available_models
        ),
        "available_models": available_models,
        "ollama_error": detail,
    }


@app.get("/documents")
def get_documents(db: Session = Depends(get_db)) -> list[dict]:
    return list_documents(db)


@app.post("/documents/upload")
def upload_documents(
    files: Annotated[list[UploadFile], File(description="One or more text-based PDF documents")],
    db: Session = Depends(get_db),
) -> dict:
    if not files:
        raise HTTPException(status_code=400, detail="Select at least one PDF file.")
    results = []
    errors = []
    for upload in files:
        try:
            content = upload.file.read(settings.max_upload_mb * 1024 * 1024 + 1)
            result = process_pdf(db, upload.filename or "uploaded.pdf", content)
            results.append(result)
        except ValueError as exc:
            errors.append({"filename": upload.filename, "error": str(exc)})
        except Exception as exc:
            errors.append({"filename": upload.filename, "error": f"Processing failed: {exc}"})
    if not results and errors:
        raise HTTPException(status_code=422, detail={"uploaded": results, "errors": errors})
    return {"uploaded": results, "errors": errors}


@app.delete("/documents/{document_id}")
def remove_document(document_id: str, db: Session = Depends(get_db)) -> dict:
    if not delete_document(db, document_id):
        raise HTTPException(status_code=404, detail="Document not found.")
    return {"deleted": True, "document_id": document_id}


@app.post("/chat")
def chat(request: ChatRequest, db: Session = Depends(get_db)) -> dict:
    started = perf_counter()
    if not is_small_talk(request.question) and not list_documents(db):
        result = {
            "answer": "Please upload and index at least one requirements PDF before asking document-specific questions. I can still help with greetings and basic conversation.",
            "sources": [],
            "retrieved_chunks": 0,
            "is_greeting": False,
            "model": settings.ollama_model,
            "processing_ms": int((perf_counter() - started) * 1000),
        }
    else:
        try:
            result = ask_documents(request.question, request.document_ids)
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"The local AI/RAG service is unavailable: {exc}") from exc
    elapsed = result.get("processing_ms", int((perf_counter() - started) * 1000))
    _record_usage(db, "question", elapsed, result.get("retrieved_chunks", 0))
    return result


@app.post("/artifacts/generate")
def create_artifact(request: GenerateRequest, db: Session = Depends(get_db)) -> dict:
    if request.kind not in ARTIFACT_LABELS:
        raise HTTPException(status_code=400, detail="Unsupported artifact type.")
    try:
        result = generate_artifact(
            db=db,
            kind=request.kind,
            focus=request.focus,
            document_ids=request.document_ids,
            quantity=request.quantity,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Artifact generation failed. Check Ollama/model status. Details: {exc}") from exc
    _record_usage(db, "artifact", result["processing_ms"], result["retrieved_chunks"])
    return result


@app.get("/analytics")
def analytics(db: Session = Depends(get_db)) -> dict:
    return build_analytics(db)


@app.post("/exports/{file_format}")
def export_artifact(file_format: str, request: ExportRequest) -> StreamingResponse:
    safe_kind = request.kind.lower()
    if file_format not in {"pdf", "xlsx"}:
        raise HTTPException(status_code=400, detail="Export format must be pdf or xlsx.")
    if file_format == "pdf":
        content = create_pdf(safe_kind, request.payload, request.title)
        media_type = "application/pdf"
        extension = "pdf"
    else:
        content = create_excel(safe_kind, request.payload)
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        extension = "xlsx"
    filename = f"qa_copilot_{safe_kind}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{extension}"
    return StreamingResponse(
        iter([content]),
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
