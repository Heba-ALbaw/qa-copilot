from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=6000)
    document_ids: list[str] | None = None


class GenerateRequest(BaseModel):
    kind: Literal[
        "test_cases",
        "scenarios",
        "acceptance_tests",
        "gap_analysis",
        "summary",
        "risk_analysis",
    ]
    focus: str | None = Field(default=None, max_length=2000)
    document_ids: list[str] | None = None
    quantity: int = Field(default=12, ge=1, le=40)


class ExportRequest(BaseModel):
    kind: str
    payload: dict[str, Any]
    title: str | None = Field(default=None, max_length=180)
