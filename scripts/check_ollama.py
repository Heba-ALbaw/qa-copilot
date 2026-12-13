"""Check whether the configured local Ollama model is available."""
import os
import sys

import requests

base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
model = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")

try:
    response = requests.get(f"{base_url}/api/tags", timeout=5)
    response.raise_for_status()
    names = [item.get("name", "") for item in response.json().get("models", [])]
except requests.RequestException as exc:
    print(f"Ollama is not reachable at {base_url}: {exc}")
    sys.exit(1)

print("Available local models:")
for name in names:
    print(f" - {name}")
if any(name == model or (":" not in model and name.split(":")[0] == model) for name in names):
    print(f"\nConfigured model is available: {model}")
else:
    print(f"\nConfigured model is missing: {model}")
    print(f"Run: ollama pull {model}")
    sys.exit(2)
