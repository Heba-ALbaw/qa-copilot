import os
from typing import Any

import requests
from dotenv import load_dotenv

load_dotenv()

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")


class APIError(RuntimeError):
    pass


def _request(method: str, path: str, **kwargs):
    try:
        response = requests.request(method, f"{API_BASE_URL}{path}", timeout=180, **kwargs)
    except requests.RequestException as exc:
        raise APIError(
            f"Cannot reach the QA Copilot API at {API_BASE_URL}. Start the FastAPI backend and try again. ({exc})"
        ) from exc
    if not response.ok:
        try:
            detail = response.json().get("detail", response.text)
        except ValueError:
            detail = response.text
        raise APIError(str(detail))
    return response


def get(path: str) -> Any:
    return _request("GET", path).json()


def post(path: str, payload: dict | None = None, files=None) -> Any:
    return _request("POST", path, json=payload, files=files).json()


def delete(path: str) -> Any:
    return _request("DELETE", path).json()


def export_file(file_format: str, kind: str, payload: dict, title: str | None = None) -> bytes:
    response = _request(
        "POST",
        f"/exports/{file_format}",
        json={"kind": kind, "payload": payload, "title": title},
    )
    return response.content
