import hashlib
import uuid
from io import BytesIO
from pathlib import Path
from typing import Any

from pypdf import PdfReader
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.models import DocumentRecord
from backend.app.services.rag_service import get_vector_store
from backend.app.services.text_utils import estimate_requirement_counts


def process_pdf(db: Session, filename: str, content: bytes) -> dict[str, Any]:
    if not filename.lower().endswith(".pdf"):
        raise ValueError("Only PDF files are supported.")
    if not content.startswith(b"%PDF"):
        raise ValueError("The uploaded file does not appear to be a valid PDF.")
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise ValueError(f"File exceeds the {settings.max_upload_mb} MB upload limit.")

    digest = hashlib.sha256(content).hexdigest()
    duplicate = db.scalar(select(DocumentRecord).where(DocumentRecord.sha256 == digest))
    if duplicate:
        return {"document": serialize_document(duplicate), "duplicate": True}

    document_id = str(uuid.uuid4())
    safe_name = Path(filename).name[:180]
    stored_path = settings.documents_dir / f"{document_id}_{safe_name}"
    reader = PdfReader(BytesIO(content))
    if reader.is_encrypted:
        try:
            decrypt_result = reader.decrypt("")
            if decrypt_result == 0:
                raise ValueError("This PDF is password-protected and cannot be processed.")
        except Exception as exc:
            raise ValueError("This PDF is password-protected and cannot be processed.") from exc

    page_texts: list[tuple[int, str]] = []
    for page_index, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            page_texts.append((page_index, text))
    if not page_texts:
        raise ValueError("No selectable text was found. Scanned PDFs need OCR before they can be indexed.")

    raw_text = "\n".join(text for _, text in page_texts)
    requirement_count, story_count = estimate_requirement_counts(raw_text)

    page_documents = [
        Document(
            page_content=text,
            metadata={"source": safe_name, "page": page_no, "document_id": document_id},
        )
        for page_no, text in page_texts
    ]
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        add_start_index=True,
    )
    chunks = splitter.split_documents(page_documents)
    if not chunks:
        raise ValueError("The PDF did not produce any searchable text chunks.")

    # Save source only after parsing succeeds, so invalid files do not leave orphaned files.
    stored_path.write_bytes(content)
    try:
        vector_ids = [str(uuid.uuid4()) for _ in chunks]
        get_vector_store().add_documents(chunks, ids=vector_ids)
    except Exception:
        stored_path.unlink(missing_ok=True)
        raise

    record = DocumentRecord(
        id=document_id,
        filename=safe_name,
        stored_path=str(stored_path),
        sha256=digest,
        size_bytes=len(content),
        page_count=len(reader.pages),
        chunk_count=len(chunks),
        requirement_count=requirement_count,
        user_story_count=story_count,
        processing_status="ready",
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return {"document": serialize_document(record), "duplicate": False}


def serialize_document(record: DocumentRecord) -> dict[str, Any]:
    return {
        "id": record.id,
        "filename": record.filename,
        "size_bytes": record.size_bytes,
        "uploaded_at": record.uploaded_at.isoformat() if record.uploaded_at else None,
        "page_count": record.page_count,
        "chunk_count": record.chunk_count,
        "requirement_count": record.requirement_count,
        "user_story_count": record.user_story_count,
        "processing_status": record.processing_status,
        "error_message": record.error_message,
    }


def list_documents(db: Session) -> list[dict[str, Any]]:
    records = db.scalars(select(DocumentRecord).order_by(DocumentRecord.uploaded_at.desc())).all()
    return [serialize_document(record) for record in records]


def delete_document(db: Session, document_id: str) -> bool:
    record = db.get(DocumentRecord, document_id)
    if not record:
        return False
    try:
        get_vector_store().delete(where={"document_id": document_id})
    finally:
        Path(record.stored_path).unlink(missing_ok=True)
        db.delete(record)
        db.commit()
    return True
