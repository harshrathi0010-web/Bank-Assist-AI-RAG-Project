"""One local, non-streaming request. No model download, proxy, redirect or remote fallback."""

import json
from http.client import HTTPConnection, HTTPException

MODEL = "qwen2.5:3b"
MAX_BYTES = 16_384
REUSE_WINDOW = "15s"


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


def _timings(result: dict) -> dict:
    """Read only numeric counters. Older servers can omit any of these fields."""

    def counter(name):
        value = result.get(name)
        return value if type(value) is int and 0 <= value <= 2**63 - 1 else None

    stats = {}
    for name in ("total", "load", "prompt_eval", "eval"):
        ns = counter(f"{name}_duration")
        stats[f"{name}_ms"] = round(ns / 1_000_000, 3) if ns is not None else None
    stats["prompt_tokens"] = counter("prompt_eval_count")
    tokens, ns = counter("eval_count"), counter("eval_duration")
    stats["output_tokens"] = tokens
    stats["tokens_per_second"] = round(tokens * 1e9 / ns, 2) if ns and tokens else None
    return stats


def compose(
    topic: str,
    language: str,
    step: str,
    patterns: tuple[str, ...],
    *,
    reuse: bool = False,
    compact: bool = False,
    timings: dict | None = None,
) -> str:
    """Constrain decoding and validate independently. Only the caller's strings can return."""
    if compact:
        # Let the CPU decode a single label. Only local code expands it to wording.
        if not 2 <= len(patterns) <= 3 or any(p.count("[STEP]") != 1 for p in patterns):
            raise ValueError("Expected two or three fixed wording options.")
        options = dict(zip("ABC"[: len(patterns)], patterns, strict=True))
        prompt = (
            "Choose the clearest support reply in the requested language. "
            "Each [STEP] stands for the same fixed text. Prefer a natural, specific "
            "follow-up without repeating facts. Return only JSON with the chosen label."
        )
    else:
        options = {p: p for p in patterns}
        prompt = (
            "Write a concise, considerate reply for a fictional support exercise. "
            "Choose the most helpful allowed wording for the topic. Avoid repeating "
            "the action. Keep [STEP] exactly once. Return only JSON matching the schema."
        )
    schema = {
        "type": "object",
        "properties": {"reply": {"type": "string", "enum": list(options)}},
        "required": ["reply"],
        "additionalProperties": False,
    }
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": prompt},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "language": language,
                        "topic": topic,
                        "action_for_STEP": step,
                        **({"options": options} if compact else {"schema": schema}),
                    },
                    ensure_ascii=False,
                ),
            },
        ],
        "format": schema,
        "stream": False,
        "keep_alive": REUSE_WINDOW if reuse else 0,
        "options": {
            "temperature": 0,
            "num_ctx": 1024,
            "num_predict": 16 if compact else 96,
            "num_thread": 2,
        },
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
        for label, pattern in options.items():
            if plan == {"reply": label}:
                if timings is not None:
                    timings.update(_timings(result))
                return pattern
        raise Unavailable("unapproved_wording")
    except (ValueError, RecursionError):
        raise Unavailable("invalid_response") from None
