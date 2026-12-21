"""Generate a local, read-only comparison of S1 and its six in-scope rows."""

import base64
import json
import subprocess
from html import escape
from pathlib import Path
from string import Template

from .collection import write_atomic
from .passages import Passage


def _original(pdf: Path, link: str) -> str:
    """Prefer a local image for viewers that block embedded PDF files."""
    try:
        image = subprocess.run(
            ["pdftoppm", "-f", "4", "-l", "4", "-singlefile", "-scale-to", "1600", "-png", "-"],
            input=pdf.read_bytes(),
            capture_output=True,
            check=True,
            timeout=30,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return f'<iframe title="S1 page 4" src="{link}#page=4&amp;view=FitH"></iframe>'
    encoded = base64.b64encode(image).decode("ascii")
    return (
        f'<a class="panel" href="{link}#page=4" target="_blank" rel="noopener">'
        f'<img src="data:image/png;base64,{encoded}" alt="S1 original table on page 4"></a>'
    )


def write_review(passages: tuple[Passage, ...], store: Path) -> None:
    rows = [p for p in passages if p.source_id == "S1"]
    if not rows:
        raise ValueError("Review requires S1. Collect S1 and run prepare.")
    source = rows[0]
    folder = store / source.source_id / source.sha256
    records = (folder / "pages-native.jsonl").read_bytes().splitlines()
    pages = {row["page"]: row["text"] for row in map(json.loads, records)}

    cards = []
    for passage in rows:
        section = passage.section
        cards.append(
            f"<article><b>{escape(section.locator)}</b> "
            f"<strong>{escape(section.topics[0].upper())}</strong>"
            f"<p>{escape(section.text)}</p></article>"
        )
    template = Template(Path(__file__).with_name("review.html").read_text(encoding="utf-8"))
    pdf = folder / "original.pdf"
    link = escape(pdf.relative_to(store).as_posix())
    html = template.substitute(
        edition=escape(source.edition),
        pdf=link,
        original=_original(pdf, link),
        native=escape(pages[4]),
        rows="\n".join(cards),
        context=escape(source.section.context),
    )
    write_atomic(store / "review.html", html.encode("utf-8"))
