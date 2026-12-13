import json
import re
from typing import Any


_GREETING_PATTERNS = [
    r"hi",
    r"hello",
    r"hey",
    r"good morning",
    r"good afternoon",
    r"good evening",
    r"how are you",
    r"how's it going",
    r"whats up",
    r"what's up",
    r"thank you",
    r"thanks",
    r"thx",
    r"good bot",
    r"who are you",
    r"what can you do",
]
_GREETING_RE = re.compile(
    r"^(?:" + "|".join(_GREETING_PATTERNS) + r")[.!?,\s]*$",
    flags=re.IGNORECASE,
)


def is_small_talk(message: str) -> bool:
    """Match only stand-alone social messages, not questions containing a task."""
    normalized = re.sub(r"\s+", " ", message.strip().lower())
    return bool(_GREETING_RE.fullmatch(normalized))


def estimate_requirement_counts(text: str) -> tuple[int, int]:
    """Heuristic dashboard counts, not a substitute for formal requirement parsing."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    requirement_lines = {
        line for line in lines
        if re.search(r"\b(shall|must|required|should|needs? to)\b|\bREQ[-_ ]?\d+\b", line, re.I)
    }
    story_lines = {
        line for line in lines
        if re.search(r"\bas an? .{2,80},?\s+i want\b|\bi want to\b", line, re.I)
    }
    return len(requirement_lines), len(story_lines)


def parse_json_response(text: str) -> dict[str, Any] | list[Any] | None:
    """Parse JSON emitted by an LLM, including common fenced/prose wrappers."""
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Find the widest outer JSON object or array in a response with leading prose.
    starts = [(cleaned.find("{"), "{"), (cleaned.find("["), "[")]
    starts = [(idx, char) for idx, char in starts if idx >= 0]
    if not starts:
        return None
    start, opener = min(starts, key=lambda item: item[0])
    closer = "}" if opener == "{" else "]"
    end = cleaned.rfind(closer)
    if end <= start:
        return None
    try:
        return json.loads(cleaned[start : end + 1])
    except json.JSONDecodeError:
        return None


def as_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return "\n".join(str(item) for item in value)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False, indent=2)
    return str(value)
