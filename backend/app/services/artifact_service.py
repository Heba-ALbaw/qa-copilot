import uuid
from time import perf_counter
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.models import ArtifactRecord
from backend.app.prompts import PROMPTS, SYSTEM_GUARDRAILS
from backend.app.services.rag_service import get_chat_model, make_context, retrieve_documents
from backend.app.services.text_utils import as_text, parse_json_response


ARTIFACT_LABELS = {
    "test_cases": "Functional Test Cases",
    "scenarios": "Test Scenarios",
    "acceptance_tests": "Acceptance Tests / UAT",
    "gap_analysis": "Requirement Gap Analysis",
    "summary": "Requirement Summary",
    "risk_analysis": "QA Risk Analysis",
}


def _fallback_payload(kind: str, raw_text: str) -> dict[str, Any]:
    if kind in {"test_cases", "scenarios", "acceptance_tests"}:
        return {"items": [], "generation_note": "The model response was not valid structured JSON.", "raw_response": raw_text}
    return {"generation_note": "The model response was not valid structured JSON.", "raw_response": raw_text}


def _normalize_payload(kind: str, parsed: Any, raw_text: str) -> dict[str, Any]:
    if parsed is None:
        return _fallback_payload(kind, raw_text)
    if isinstance(parsed, list):
        parsed = {"items": parsed}
    if not isinstance(parsed, dict):
        return _fallback_payload(kind, raw_text)

    if kind in {"test_cases", "scenarios", "acceptance_tests"}:
        items = parsed.get("items") or parsed.get("test_cases") or parsed.get("scenarios") or []
        if not isinstance(items, list):
            items = []
        normalized: list[dict[str, Any]] = []
        id_prefix = {"test_cases": "TC", "scenarios": "TS", "acceptance_tests": "UAT"}[kind]
        for index, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                continue
            steps = item.get("steps", [])
            if not isinstance(steps, list):
                steps = [str(steps)] if steps else []
            normalized.append({
                "id": str(item.get("id") or f"{id_prefix}-{index:03d}"),
                "title": as_text(item.get("title") or item.get("name") or "Untitled test"),
                "type": as_text(item.get("type") or ("acceptance" if kind == "acceptance_tests" else "functional")),
                "preconditions": as_text(item.get("preconditions")),
                "steps": [as_text(step) for step in steps],
                "expected_result": as_text(item.get("expected_result") or item.get("acceptance_criteria")),
                "acceptance_criteria": as_text(item.get("acceptance_criteria")),
                "priority": as_text(item.get("priority") or "Medium"),
                "severity": as_text(item.get("severity") or "Major"),
                "business_role": as_text(item.get("business_role")),
                "requirement_reference": as_text(item.get("requirement_reference") or "Not specified"),
            })
        parsed["items"] = normalized
        return parsed

    if kind == "gap_analysis":
        for key in ["ambiguities", "missing_requirements", "contradictions", "missing_acceptance_criteria", "risks"]:
            if not isinstance(parsed.get(key), list):
                parsed[key] = []
        return parsed
    if kind == "risk_analysis":
        if not isinstance(parsed.get("risks"), list):
            parsed["risks"] = []
        return parsed
    if kind == "summary":
        for key in ["executive_summary", "functional_summary", "technical_summary"]:
            parsed[key] = as_text(parsed.get(key))
        if not isinstance(parsed.get("key_unknowns"), list):
            parsed["key_unknowns"] = []
        return parsed
    return parsed


def _artifact_query(kind: str, focus: str | None) -> str:
    prompts = {
        "test_cases": "functional requirements user workflows business rules validation positive negative boundary edge cases",
        "scenarios": "end-to-end user journeys happy paths negative flows integrations regression scenarios",
        "acceptance_tests": "acceptance criteria UAT business outcomes user stories",
        "gap_analysis": "requirements ambiguities missing details contradictions acceptance criteria risks dependencies",
        "summary": "document overview functional requirements technical architecture integrations constraints",
        "risk_analysis": "security privacy reliability performance operational dependencies failure risks",
    }
    return f"{prompts[kind]}. Focus: {focus}" if focus else prompts[kind]


def generate_artifact(db: Session, kind: str, focus: str | None, document_ids: list[str] | None, quantity: int) -> dict[str, Any]:
    started = perf_counter()
    results = retrieve_documents(
        _artifact_query(kind, focus),
        k=max(settings.retrieval_k * 3, 16),
        document_ids=document_ids,
    )
    results = [item for item in results if item[1] >= settings.retrieval_min_relevance]
    if not results:
        raise ValueError("No relevant document content was found. Upload and process at least one text-based PDF first.")
    context, sources = make_context(results)
    prompt = PROMPTS[kind].format(
        quantity=quantity,
        focus=focus or "All relevant requirements in the uploaded documents",
        context=context,
    )
    response = get_chat_model(json_mode=True).invoke([
        SystemMessage(content=SYSTEM_GUARDRAILS),
        HumanMessage(content=prompt),
    ]).content
    raw_text = "\n".join(str(part) for part in response) if isinstance(response, list) else str(response)
    payload = _normalize_payload(kind, parse_json_response(raw_text), raw_text)
    processing_ms = int((perf_counter() - started) * 1000)
    items = payload.get("items", [])
    if kind == "gap_analysis":
        total_items = sum(len(payload.get(key, [])) for key in ["ambiguities", "missing_requirements", "contradictions", "missing_acceptance_criteria", "risks"])
    elif kind == "risk_analysis":
        total_items = len(payload.get("risks", []))
    else:
        total_items = len(items) if isinstance(items, list) else 0

    artifact = ArtifactRecord(
        id=str(uuid.uuid4()),
        kind=kind,
        label=ARTIFACT_LABELS[kind],
        payload=payload,
        processing_ms=processing_ms,
        total_items=total_items,
    )
    db.add(artifact)
    db.commit()
    return {
        "id": artifact.id,
        "kind": kind,
        "label": artifact.label,
        "payload": payload,
        "sources": sources,
        "retrieved_chunks": len(results),
        "processing_ms": processing_ms,
        "model": settings.ollama_model,
        "total_items": total_items,
    }
