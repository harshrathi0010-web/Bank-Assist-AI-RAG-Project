"""One local, non-streaming request. No model download, proxy, redirect or remote fallback."""

import json
from http.client import HTTPConnection, HTTPException

MODEL = "qwen2.5:3b"
MAX_BYTES = 16_384


class Unavailable(Exception):
    """A fixed diagnostic code for the CLI. Never show an error body or a raw completion."""


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field")
        result[key] = value
    return result


def _object(raw: str) -> dict:
    obj = json.loads(raw, object_pairs_hook=_unique)
    if not isinstance(obj, dict):
        raise ValueError("Expected a JSON object")
    return obj


def _post(payload: dict) -> bytes:
    conn = HTTPConnection("127.0.0.1", 11434, timeout=45)
    try:
        conn.request(
            "POST",
            "/api/chat",
            json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            {"Content-Type": "application/json", "Connection": "close"},
        )
        with conn.getresponse() as response:
            if response.status == 404:
                raise Unavailable("model_or_endpoint_missing")
            if response.status != 200:
                raise Unavailable("ollama_error")
            if response.headers.get_content_type() != "application/json":
                raise Unavailable("invalid_response")
            if response.length is not None and response.length > MAX_BYTES:
                raise Unavailable("oversize_response")
            raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise Unavailable("oversize_response")
            if response.length:
                raise Unavailable("incomplete_response")
            return raw
    except TimeoutError:
        raise Unavailable("timeout") from None
    except (OSError, HTTPException):
        raise Unavailable("ollama_unavailable") from None
    finally:
        conn.close()


def compose(topic: str, language: str, step: str, patterns: tuple[str, ...]) -> str:
    """Constrain decoding and validate independently. Only the caller's strings can return."""
    schema = {
        "type": "object",
        "properties": {"reply": {"type": "string", "enum": list(patterns)}},
        "required": ["reply"],
        "additionalProperties": False,
    }
    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Write a concise, considerate reply for a fictional support exercise. "
                    "Choose the most helpful allowed wording for the topic. Avoid repeating "
                    "the action. Keep [STEP] exactly once. Return only JSON matching the schema."
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "language": language,
                        "topic": topic,
                        "action_for_STEP": step,
                        "schema": schema,
                    },
                    ensure_ascii=False,
                ),
            },
        ],
        "format": schema,
        "stream": False,
        "keep_alive": 0,
        "options": {"temperature": 0, "num_ctx": 1024, "num_predict": 96, "num_thread": 2},
    }
    try:
        result = _object(_post(payload).decode("utf-8"))
        message = result.get("message")
        if (
            result.get("model") != MODEL
            or result.get("done") is not True
            or result.get("done_reason") != "stop"
            or "error" in result
            or not isinstance(message, dict)
            or message.get("role") != "assistant"
            or message.get("tool_calls")
            or not isinstance(message.get("content"), str)
        ):
            raise Unavailable("invalid_response")
        plan = _object(message["content"])
        for pattern in patterns:
            if plan == {"reply": pattern}:
                return pattern
        raise Unavailable("unapproved_wording")
    except (ValueError, RecursionError):
        raise Unavailable("invalid_response") from None
