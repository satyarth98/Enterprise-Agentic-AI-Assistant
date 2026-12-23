import json
import os
from .connectors import http_json

def available():
    return bool(os.getenv("OPENAI_API_KEY"))

def complete(messages):
    response = http_json(
        os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/") + "/chat/completions",
        {"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"], "Content-Type": "application/json"},
        {"model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"), "messages": messages, "response_format": {"type": "json_object"}}
    )
    return json.loads(response["choices"][0]["message"]["content"]), response.get("usage", {}).get("total_tokens", 0)
