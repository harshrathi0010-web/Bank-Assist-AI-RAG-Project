"""Constrained local wording, shared model budget and deterministic fallback."""

from ..lab.ollama import Unavailable
from ..lab.selection import select
from .prompts import allowed


def generate(context, choose, model_lock):
    patterns = allowed(context)
    fallback = patterns[1].replace("[STEP]", context.step)
    if not choose:
        return fallback, "template"
    if not model_lock.acquire(blocking=False):
        return fallback, "busy_fallback"
    try:
        pattern, _ = select(
            choose,
            context.title,
            context.language,
            context.step,
            patterns,
            scope=("guide", context.key, context.revision),
        )
        if pattern in patterns:
            return pattern.replace("[STEP]", context.step), "qwen"
    except (Unavailable, OSError, ValueError):
        pass
    finally:
        model_lock.release()
    return fallback, "template_fallback"
