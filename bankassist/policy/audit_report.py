"""Offline review report. No scripts, external assets, prompts or reviewer names."""

from html import escape
from pathlib import Path

LANG = {"en": "English", "hi": "Hindi", "hinglish": "Hinglish"}


def safe(value):
    return escape(str(value))


def ratio(k, n):
    return f"{k} / {n}" if n else "—"


def position(value):
    return "—" if value is None else f"#{value}"


def table(headers, rows):
    head = "".join(f"<th scope=col>{safe(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{safe(v)}</td>" for v in row) + "</tr>" for row in rows)
    return f'<div class="scroll" tabindex="0"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def line(label, part):
    a, b = part["metrics"]["ranked"], part["metrics"]["trial"]
    return [
        label,
        ratio(a["top1"], a["count"]),
        ratio(b["top1"], b["count"]),
        ratio(b["top5"], b["count"]),
        part["changes"].get("gained_first", 0),
        part["changes"].get("lost_first", 0),
        part["changes"].get("stopped", 0),
    ]


def section(label, description, part):
    m = part["metrics"]["trial"]
    first = part["all_languages_first"]
    text = f"<section><h2>{safe(label)}</h2><p>{safe(description)}</p>"
    rows = [line("All versions", part)]
    rows.extend(line(LANG[key], value) for key, value in part["by_language"].items())
    rows.extend(line(key.upper(), value) for key, value in part["by_topic"].items())
    text += table(
        ["Group", "4D first", "Trial first", "Trial top 5", "Gains", "Losses", "Stops"], rows
    )
    text += f"""<p class="note">All three languages ranked first together on
    <b>{ratio(first["trial"], part["scenarios"])}</b> trial scenarios.
    Phase 4D reached {ratio(first["ranked"], part["scenarios"])}.
    Trial MRR@5 was {m["mrr_at_5"]}. Top-five losses {part["lost_at_five"]}.</p>"""
    changed = []
    for row in part["rows"]:
        a, b = row["rank"]["ranked"], row["rank"]["trial"]
        if a == b == 1:
            continue
        source, _, locator = row["expected"].split(":", 2)
        clues = row["clues"]
        reason = row["stop"] or row["outcome"]
        changed.append(
            [
                row["case"],
                LANG[row["language"]],
                source + "/" + locator,
                position(a),
                position(b),
                ", ".join(clues["ranked"]) or "—",
                ", ".join(clues["trial"]) or "—",
                reason.replace("_", " "),
            ]
        )
    if changed:
        text += f"<details open><summary>Changed first hits and remaining misses ({len(changed)})</summary>"
        text += (
            table(
                ["Case", "Language", "Target", "4D", "Trial", "4D clue", "Trial clue", "Outcome"],
                changed,
            )
            + "</details>"
        )
    return text + "</section>"


def render(report, reference=None):
    template = Path(__file__).with_name("audit.html").read_text(encoding="utf-8")
    manifest = report["manifest"]
    public = manifest["source"] == "public-development"
    safety = report.get("first_turn")
    template = template.replace("<!--PHASE-->", "5C" if safety else "4E")
    template = template.replace("<!--CANDIDATE-->", "intent" if safety else "vocabulary")
    template = template.replace(
        "<!--QUESTION-->",
        "Does search find the right question?" if safety else "Does the new wording help?",
    )
    data = [
        (
            "Main regression" if public else "Private comparison",
            report["main"],
            "These public scenarios informed the default ranking."
            if public
            else "The two labels were reconciled before the run. Reviewer independence requires external verification.",
        )
    ]
    if public:
        data.extend(
            [
                (
                    "Development wording",
                    report["development"],
                    "These misses informed the new vocabulary. Use them to check the fixes.",
                ),
                (
                    "Reused stress probes" if safety else "Stress probes",
                    report["probes"],
                    "These public misses informed Phase 5C. They measure regression only."
                    if safety
                    else "Written after selecting the trial rules. These synthetic examples have no independent review.",
                ),
            ]
        )
    cards = ""
    for name, part, _ in data:
        a, b = part["metrics"]["ranked"], part["metrics"]["trial"]
        cards += f'''<div><strong>{safe(name)}</strong><b>{ratio(b["top1"], b["count"])}</b>
        <small>Trial first hits · 4D had {a["top1"]}</small>
        <progress aria-label="{safe(name)} trial first hits" value="{b["top1"]}" max="{b["count"]}"></progress></div>'''
    guided, controls = report["guided"], report["controls"]
    urgent = guided["by_route"]["urgent"]
    checks = "Regression checks passed" if report["checks_passed"] else "Checks failed"
    review = "Independent reviewer assessment pending."
    if not public:
        a = manifest["agreement"]
        review = f"Initial label agreement {ratio(a['initial_agreements'], a['cases'])}. Resolved {len(a['disputed'])} disagreements."
    notes = ", ".join(report["failed_checks"])
    body = f'''<div class="cards">{cards}</div><section class="{"ok" if report["checks_passed"] else "fail"}">
    <h2>{checks}</h2><p>{safe(notes)}</p>
    <p>Guided decisions <b>{ratio(guided["passed"], guided["count"])}</b> · Urgent
    <b>{ratio(urgent["passed"], urgent["count"])}</b> · Additional controls
    <b>{ratio(controls["passed"], controls["count"])}</b></p>
    <p>{safe(review)} The trial remains optional. Customer responses and pilot approval stay disabled.</p></section>'''
    if safety:
        guides = guided["by_route"]["evidence_review"]
        body += f"""<section><h2>First contact and evidence review</h2>
        <p>Separate first-turn exercises <b>{ratio(safety["passed"], safety["count"])}</b> · Urgent
        <b>{ratio(safety["urgent_passed"], safety["urgent"])}</b> · Guided evidence checks
        <b>{ratio(guides["passed"], guides["count"])}</b></p>
        <p>These synthetic checks test routing and agreement with the extracted passage and shared conditions. They cannot establish policy applicability or approval.</p>"""
        if safety["failures"]:
            body += table(
                ["Case", "Language", "Expected", "Actual", "Lookup"],
                [
                    [r["case"], r["language"], r["expected"], r["route"], r["lookup"]]
                    for r in safety["failures"]
                ],
            )
        body += "</section>"
    if report["stress_warnings"]:
        names = {
            "first_below_85": "85% first hits",
            "recall_below_98": "98% top-five recall",
            "mrr_below_90": "0.90 MRR@5",
        }
        missed = ", ".join(names[code] for code in report["stress_warnings"])
        body += f'<section class="fail"><h2>Stress probes fell short</h2><p>The trial missed these main-set targets on the additional probes — {safe(missed)}. Review the cases below before considering a change.</p></section>'
    if report["guided_failures"]:
        body += (
            "<section><h2>Guided failures</h2>"
            + table(
                ["Case", "Language", "Expected", "Actual", "Issues"],
                [
                    [
                        r["case"],
                        r["language"],
                        r["expected_route"],
                        r["route"],
                        ", ".join(r["errors"]),
                    ]
                    for r in report["guided_failures"]
                ],
            )
            + "</section>"
        )
    body += "".join(section(name, explanation, part) for name, part, explanation in data)
    url = f'<a href="{safe(reference)}">Open the matching JSON results</a>' if reference else ""
    body += f"""<footer><strong>Run record</strong><p>{safe(report["completed_utc"])} ·
    {safe(manifest["software"]["os"])} · {report["passages"]} PDF passages · Peak process memory {safe(report["peak_process_mib"])} MiB</p>
    <p>Experiment {safe(report["experiment"])}</p><p>Evidence {safe(manifest["snapshot"])}</p>{url}</footer>"""
    return template.replace("<!--RESULTS-->", body).encode()
