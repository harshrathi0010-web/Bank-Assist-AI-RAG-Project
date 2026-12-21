"""Version-specific layouts for research passages. Unknown structures fail closed."""

import re
from dataclasses import dataclass

from .catalog import Topic


@dataclass(frozen=True)
class SectionText:
    locator: str
    topics: tuple[Topic, ...]
    pages: tuple[int, ...]
    heading: str
    text: str
    context: str = ""
    context_pages: tuple[int, ...] = ()


def clean(text: str) -> str:
    """Normalise only whitespace. Keep symbols, numbers, negation and punctuation."""
    return " ".join(text.split())


def _split_once(text: str, marker: str) -> tuple[str, str]:
    if text.count(marker) != 1:
        raise ValueError(f"Missing or repeated boundary {marker!r}")
    before, after = text.split(marker)
    return before.strip(), after.strip()


def payment_rows(pages: dict[int, str]) -> list[SectionText]:
    """S1 annex. Parse the table before flattening wrapped lines."""
    _, instructions = _split_once(clean(pages[3]), "General Instructions covering the TAT")
    instructions = instructions.lstrip(" :")
    if not instructions.startswith("1.") or "7. Domestic transactions" not in instructions:
        raise ValueError("Incomplete S1 shared instructions")

    # The IMPS section marks a boundary, but falls outside S1's catalog topics.
    headings = {
        "1": ("Automated Teller Machines", "atm"),
        "2": ("Card Transaction", "cards"),
        "3": ("Immediate Payment System", None),
        "4": ("Unified Payments Interface", "upi"),
    }
    table = pages[4]
    markers = list(re.finditer(r"(?m)^[ \t]*([0-9]+|[a-z])[ \t]+(?=\S)", table))
    if [m[1] for m in markers] != ["1", "a", "2", "a", "b", "c", "3", "a", "4", "a", "b"]:
        raise ValueError("Unexpected S1 row boundaries")
    rows = []
    heading, section, shared = "", "", ""
    topic = None
    for index, mark in enumerate(markers):
        end = markers[index + 1].start() if index + 1 < len(markers) else len(table)
        block = clean(table[mark.end() : end])
        label = mark[1]
        if label in headings:
            section = label
            expected, topic = headings[section]
            if not block.startswith(expected):
                raise ValueError("Unexpected S1 section")
            heading = block
            continue
        if topic is None:
            continue
        locator = f"{section}({label})"
        # The PDF merges the last two columns across 2(b) and 2(c).
        # PyPDF emits their text just once, between the two incidents.
        if locator == "2(b)":
            _, tail = _split_once(block, "Auto-reversal")
            shared = f"Auto-reversal {tail}"
        if locator == "2(c)":
            if "₹" in block or "T +" in block or not shared:
                raise ValueError("Check the shared card cells")
            block = f"{block} {shared}"
        if block.count("₹") != 1 or not re.search(r"T\s*\+\s*\d+", block):
            raise ValueError(f"Incomplete S1 row {locator}")
        if locator == "4(a)" and ("beneficiary" not in block or "merchant" in block):
            raise ValueError("Review the UPI transfer row")
        if locator == "4(b)" and ("merchant" not in block or "beneficiary" in block):
            raise ValueError("Review the UPI merchant row")
        rows.append(SectionText(locator, (topic,), (4,), heading, block, instructions, (3,)))
    return rows


def _faq(pages: dict[int, str], topic: Topic, numbers: tuple[int, ...]) -> list[SectionText]:
    """Join page continuations, then cut from a question to the next question."""
    prefix = r"Q\s+" if topic == "kyc" else ""
    pattern = re.compile(rf"(?m)^[ \t]*{prefix}(\d+)\.[ \t]+")
    parts = []
    for page, raw in sorted(pages.items()):
        lines = raw.strip().splitlines()
        if lines and lines[0].strip() == str(page):
            lines = lines[1:]
        parts.append("\n".join(lines).strip())

    # Keep the page boundary until after locating the start and end of the answer.
    text = "\n\f\n".join(parts)
    markers = list(pattern.finditer(text))
    labels = [int(marker[1]) for marker in markers]
    if labels != sorted(set(labels)):
        raise ValueError("Duplicate or unordered FAQ numbers")
    results = []
    for number in numbers:
        if number not in labels or number + 1 not in labels:
            raise ValueError(f"Missing FAQ boundary for Q{number}")
        index = labels.index(number)
        start = markers[index].end()
        block = text[start : markers[index + 1].start()].strip()
        start_page = text.count("\f", 0, start)
        locations = tuple(sorted(pages)[start_page : start_page + 1 + block.count("\f")])
        question, answer = _split_once(clean(block), "Ans.")
        if not question or not answer:
            raise ValueError(f"Incomplete Q{number}")
        results.append(SectionText(f"Q{number}", (topic,), locations, question, answer))
    return results


def kyc_faq(pages: dict[int, str]) -> list[SectionText]:
    return _faq(pages, "kyc", (24, 26))


def atm_faq(pages: dict[int, str]) -> list[SectionText]:
    return _faq(pages, "atm", (18, 19, 20, 21, 22))


def advisory(pages: dict[int, str]) -> list[SectionText]:
    title = "RBI cautions against frauds in the name of KYC updation"
    _, content = _split_once(clean(pages[1]), title)
    # Stop before the signature and contact footer.
    body, count = re.subn(r"\s+\([^()]+\)\s+Press Release:.*$", "", content)
    if count != 1:
        raise ValueError("Missing S3 signature boundary")
    if "Do’s" not in body or "Don’ts" not in body:
        raise ValueError("Incomplete S3 advisory")
    return [SectionText("advisory", ("fraud", "kyc"), (1,), title, body)]


# Layouts belong to specific revisions. Review page boundaries again on any change.
LAYOUTS = {
    "S1": (
        "ade228d418b746a0a757257421d7ecb2f719425c679207237cb49a1b7a88489e",
        (3, 4),
        payment_rows,
    ),
    "S3": ("8c6bb36ee85bb58e7df97ed36334046ce6ca5f0f4330f4ce337ff3803c2e0829", (1,), advisory),
    "S8": ("a0532fbb8b096053ba1cec6b5ac83393f59fa3f034e6c5f68f623b51e4baa001", (6, 7, 8), kyc_faq),
    "S9": ("1afd706aad2dd70d82bd0a94aed779efa4cff153be123fa08bb66c0eb75ca35d", (3,), atm_faq),
}
