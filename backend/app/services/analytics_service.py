from collections import Counter, defaultdict
from statistics import mean
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import ArtifactRecord, DocumentRecord, UsageEvent


def build_analytics(db: Session) -> dict[str, Any]:
    documents = db.scalars(select(DocumentRecord)).all()
    artifacts = db.scalars(select(ArtifactRecord).order_by(ArtifactRecord.created_at.asc())).all()
    events = db.scalars(select(UsageEvent)).all()

    total_pages = sum(doc.page_count for doc in documents)
    req_count = sum(doc.requirement_count for doc in documents)
    story_count = sum(doc.user_story_count for doc in documents)

    test_type_counts: Counter[str] = Counter()
    priority_counts: Counter[str] = Counter()
    artifact_kind_counts: Counter[str] = Counter()
    risk_counts: Counter[str] = Counter()
    issue_counts: Counter[str] = Counter()
    issue_severity: dict[str, Counter[str]] = defaultdict(Counter)
    risk_matrix: dict[str, Counter[str]] = defaultdict(Counter)
    gap_trend: dict[str, Counter[str]] = defaultdict(Counter)
    test_case_total = 0

    for artifact in artifacts:
        artifact_kind_counts[artifact.kind] += 1
        payload = artifact.payload or {}
        if artifact.kind in {"test_cases", "acceptance_tests"}:
            items = payload.get("items", [])
            if isinstance(items, list):
                test_case_total += len(items)
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    kind = str(item.get("type", "functional")).lower().replace(" ", "_")
                    test_type_counts[kind] += 1
                    priority_counts[str(item.get("priority", "Medium")).title()] += 1
        if artifact.kind == "gap_analysis":
            artifact_day = artifact.created_at.date().isoformat() if artifact.created_at else "Unknown"
            for key in ["ambiguities", "missing_requirements", "contradictions", "missing_acceptance_criteria", "risks"]:
                entries = payload.get(key, []) or []
                issue_counts[key] += len(entries)
                gap_trend[artifact_day][key] += len(entries)
                for entry in entries:
                    if isinstance(entry, dict):
                        severity = str(entry.get("severity", "Unknown")).title()
                        if severity in {"High", "Medium", "Low"}:
                            issue_severity[key][severity] += 1
        if artifact.kind == "risk_analysis":
            for risk in payload.get("risks", []) or []:
                if isinstance(risk, dict):
                    risk_counts[str(risk.get("severity", "Unknown")).title()] += 1
                    likelihood = str(risk.get("likelihood", "Unknown")).title()
                    impact = str(risk.get("impact", "Unknown")).title()
                    if likelihood in {"High", "Medium", "Low"} and impact in {"High", "Medium", "Low"}:
                        risk_matrix[likelihood][impact] += 1

    event_times = [event.processing_ms for event in events if event.processing_ms > 0]
    questions_asked = sum(1 for event in events if event.event_type == "question")
    generated_artifacts = sum(1 for event in events if event.event_type == "artifact")
    retrieved_chunks = sum(event.retrieved_chunks for event in events)
    daily_activity: dict[str, Counter[str]] = defaultdict(Counter)
    for event in events:
        day = event.created_at.date().isoformat() if event.created_at else "Unknown"
        if event.event_type == "question":
            daily_activity[day]["questions"] += 1
        elif event.event_type == "artifact":
            daily_activity[day]["artifacts"] += 1

    return {
        "documents": {
            "total_documents": len(documents),
            "total_pages": total_pages,
            "requirements_count": req_count,
            "user_stories_count": story_count,
            "ready_documents": sum(1 for doc in documents if doc.processing_status == "ready"),
        },
        "qa_metrics": {
            "total_generated_test_cases": test_case_total,
            "positive_tests": test_type_counts["positive"],
            "negative_tests": test_type_counts["negative"],
            "boundary_tests": test_type_counts["boundary"],
            "edge_tests": test_type_counts["edge"],
            "functional_tests": test_type_counts["functional"],
            "high_priority_tests": priority_counts["High"],
            "medium_priority_tests": priority_counts["Medium"],
            "low_priority_tests": priority_counts["Low"],
            "test_type_distribution": dict(test_type_counts),
            "priority_distribution": dict(priority_counts),
        },
        "requirement_analysis": {
            "missing_requirements": issue_counts["missing_requirements"],
            "ambiguous_requirements": issue_counts["ambiguities"],
            "contradictions": issue_counts["contradictions"],
            "missing_acceptance_criteria": issue_counts["missing_acceptance_criteria"],
            "risks": issue_counts["risks"] + sum(risk_counts.values()),
            "risk_severity_distribution": dict(risk_counts),
            "issue_distribution": dict(issue_counts),
            "issue_severity_matrix": {category: dict(severities) for category, severities in issue_severity.items()},
            "risk_matrix": {likelihood: dict(impacts) for likelihood, impacts in risk_matrix.items()},
            "quality_trend": [{"date": day, **dict(values)} for day, values in sorted(gap_trend.items())],
            "coverage_note": "Coverage percentage is not calculated unless requirements are traceably linked to test cases.",
        },
        "ai_usage": {
            "questions_asked": questions_asked,
            "generated_artifacts": generated_artifacts,
            "average_processing_ms": round(mean(event_times), 1) if event_times else 0,
            "retrieved_chunks": retrieved_chunks,
            "artifact_type_distribution": dict(artifact_kind_counts),
            "daily_activity": [{"date": day, **dict(values)} for day, values in sorted(daily_activity.items())],
        },
        "recent_artifacts": [
            {
                "id": artifact.id,
                "kind": artifact.kind,
                "label": artifact.label,
                "created_at": artifact.created_at.isoformat() if artifact.created_at else None,
                "total_items": artifact.total_items,
                "processing_ms": artifact.processing_ms,
            }
            for artifact in artifacts[-8:][::-1]
        ],
    }
