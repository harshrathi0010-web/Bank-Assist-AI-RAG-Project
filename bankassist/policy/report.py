"""Render an offline scorecard using the fixed development cases only."""

from html import escape
from pathlib import Path
from string import Template

from .evaluate import METHODS
from .probes import CASES, LANGUAGES


def short(key: str) -> str:
    source, _, locator = key.split(":", 2)
    return escape(f"{source} · {locator}")


def scores(metrics: dict) -> str:
    rows = []
    for method in METHODS:
        m = metrics[method]
        rows.append(
            f"<tr><th>{method.upper()}</th><td>{m['top1']} / {m['count']}</td>"
            f"<td>{m['top5']} / {m['count']}</td><td>{m['recall_at_5']:.1%}</td>"
            f"<td>{m['mrr_at_5']:.3f}</td><td>{m['p95_ms'] if m['timed'] else '—'}</td></tr>"
        )
    return "".join(rows)


def case(row: dict) -> str:
    lang = row["language"]
    text = CASES[int(row["case"][1:]) - 1][3 + LANGUAGES.index(lang)]
    expected = row["expected"]
    rank = row["rank"]["hybrid"]
    outcome = f"Rank {rank}" if rank else "Outside top 5"
    orders = []
    for name in METHODS:
        labels = [
            f"<mark>{short(key)}</mark>" if key == expected else short(key)
            for key in row["top_five"][name]
        ]
        orders.append(
            f"<p><b>{name.upper()}</b> {' &nbsp; / &nbsp; '.join(labels) or 'No hits'}</p>"
        )
    bounds = row["filtered"]
    names = ", ".join(escape(v) for v in (bounds["filters"] or {}).values() if v)
    scoped = " / ".join(short(key) for key in bounds["hits"]) or "No hits"
    orders.append(
        f"<p>After filters · {names or 'no matching filter'} · {bounds['candidates']} eligible</p><p>{scoped}</p>"
    )
    return (
        f'<details><summary><span class="rank">{outcome}</span>'
        f"<small>{escape(row['case'])} · {escape(lang.upper())} · {escape(row['topic'].upper())}</small>"
        f'<span lang="{lang if lang != "hinglish" else "hi-Latn"}">{escape(text)}</span>'
        f"</summary><section>Expected <strong>{short(expected)}</strong>"
        f"{''.join(orders)}</section></details>"
    )


def render(report: dict) -> bytes:
    rows = report["results"]
    misses = [r for r in rows if r["rank"]["hybrid"] != 1]
    correct = [r for r in rows if r["rank"]["hybrid"] == 1]
    groups = []
    for key in ("by_language", "by_topic"):
        for group, metrics in report[key].items():
            groups.append(
                f"<tr><th>{escape(group.upper())}</th>"
                + "".join(f"<td>{metrics[m]['top1']} / {metrics[m]['count']}</td>" for m in METHODS)
                + "</tr>"
            )
    failed = "".join(
        f"<p>{escape(c['id'])} · expected {escape(c['expected'])}, got {escape(c['actual'])}</p>"
        for c in report["stops"]
        if not c["passed"]
    )
    template = Template(Path(__file__).with_name("report.html").read_text(encoding="utf-8"))
    return template.substitute(
        narrowed=report["filtered_search"]["top1"],
        single=report["filtered_search"]["single_candidate"],
        snapshot=escape(report["snapshot"]),
        probes=escape(report["probe_revision"]),
        count=len(rows),
        distinct=report["distinct_cases"],
        parents=report["passages"],
        scores=scores(report["overall"]),
        groups="".join(groups),
        failed=failed,
        passes=report["stops_passed"],
        total=len(report["stops"]),
        errors=len(misses),
        misses="".join(map(case, misses)) or "<p>No misses in this run.</p>",
        correct="".join(map(case, correct)),
        hits=len(correct),
    ).encode()
