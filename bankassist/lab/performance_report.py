"""Static, offline diagnostics for one synthetic benchmark run."""

from html import escape
from pathlib import Path
from string import Template


def _seconds(ms):
    if ms is None:
        return "—"
    return f"{ms / 1000:.2f} s" if ms >= 1000 else f"{ms:.1f} ms"


def _change(before, after):
    if before <= 0:
        return "Insufficient timing resolution"
    delta = 100 * (after - before) / before
    if abs(delta) < 0.05:
        return "No measurable difference"
    return f"{abs(delta):.1f}% {'less' if delta < 0 else 'more'} time with sharing"


def _table(headers, rows):
    headings = "".join(f"<th scope='col'>{escape(h)}</th>" for h in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(str(x))}</td>" for x in row) + "</tr>" for row in rows
    )
    return (
        f'<div class="scroll" tabindex="0"><table><thead><tr>{headings}</tr></thead>'
        f"<tbody>{body}</tbody></table></div>"
    )


def _metric(label, before, after, note=None):
    return (
        f"<section><h2>{label}</h2><strong>{_seconds(before)} → {_seconds(after)}</strong>"
        f"<p>{note or _change(before, after)}</p></section>"
    )


def dashboard(report: dict) -> bytes:
    passes = report["passes"]
    a, b = passes["separate"], passes["shared"]
    cards = _metric(
        "Retrieval · five cases", a["retrieval"]["batch_ms"], b["retrieval"]["batch_ms"]
    )
    detail = "<article><h2>Retrieval only</h2>Ollama was not contacted. Run the full benchmark to measure model timing.</article>"
    if report["model"]:
        old, new = a["model"], b["model"]
        blocked = new["reuse_blocked"]
        warning = ""
        note = None
        if blocked:
            note = "Reuse comparison incomplete"
            warning = (
                "<p class='notice'>Limited or unknown memory headroom. Immediate release "
                "was requested for remaining calls. Avoid drawing a speed conclusion.</p>"
            )
        cards += _metric(
            "Qwen · first call",
            old["calls"][0]["round_trip_ms"],
            new["calls"][0]["round_trip_ms"],
            "Starting model state unverified",
        )
        cards += _metric(
            "Qwen · next two, median", old["followup_median_ms"], new["followup_median_ms"], note
        )
        rows = []
        for label, group in (("Release", old), ("Reuse trial", new)):
            for call in group["calls"]:
                stats = call["server"]
                rows.append(
                    [
                        label,
                        call["case"],
                        call["keep_alive"],
                        _seconds(call["round_trip_ms"]),
                        *(_seconds(stats.get(k)) for k in ("load_ms", "prompt_eval_ms", "eval_ms")),
                        stats.get("prompt_tokens")
                        if stats.get("prompt_tokens") is not None
                        else "—",
                        stats.get("output_tokens")
                        if stats.get("output_tokens") is not None
                        else "—",
                        stats.get("tokens_per_second") or "—",
                    ]
                )
        table = _table(
            [
                "Mode",
                "Case",
                "Keep",
                "Round trip",
                "Load",
                "Prompt",
                "Generate",
                "In",
                "Out",
                "Out/s",
            ],
            rows,
        )
        changed = escape(", ".join(report["wording_changes"])) or "None"
        detail = f"""<article><h2>What took time?</h2>{warning}
        <p>Three matched calls per mode. Keep shows how long the client asked Ollama to retain Qwen. Actual residency can vary.
        In and Out count tokens. Out/s measures output tokens per second. A dash marks an unavailable metric.</p>
        {table}<p>Cases with different wording · {changed}. Both methods must preserve the handbook action.</p>
        <p>If load dominates, try short reuse. If prompt or generation dominates, look at token counts.
        Round trip includes request overhead. Server stages may not add up to it.</p></article>"""
    ram_rows = []
    for name, group in (("Separate", a), ("Shared", b)):
        for phase in ("retrieval", "model"):
            if phase not in group:
                continue
            host = group[phase]["host"]
            ram_rows.append(
                [
                    name,
                    phase.capitalize(),
                    *(
                        host[k] if host[k] is not None else "—"
                        for k in ("start_available_mib", "min_available_mib", "peak_used_mib")
                    ),
                    host["samples"],
                ]
            )
    ram = _table(
        ["Mode", "Phase", "Start available", "Min available", "Peak used", "Samples"], ram_rows
    )
    template = Template(Path(__file__).with_name("performance.html").read_text(encoding="utf-8"))
    return template.substitute(
        title=escape(report["model"] or "Retrieval only"),
        stamp=escape(report["completed_utc"]),
        language=escape(report["language"]),
        order=escape(" then ".join(report["order"])),
        cards=cards,
        detail=detail,
        ram=ram,
    ).encode("utf-8")
