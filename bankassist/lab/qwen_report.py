"""Make a standalone preference exercise. Votes can be downloaded locally by the reviewer."""

import json
from pathlib import Path


def comparison(report: dict) -> bytes:
    template = Path(__file__).with_name("qwen_compare.html").read_text(encoding="utf-8")
    data = json.dumps(report, ensure_ascii=False, allow_nan=False, sort_keys=True).replace(
        "<", "\\u003c"
    )
    return template.replace("/*REPORT*/", data).encode("utf-8")
