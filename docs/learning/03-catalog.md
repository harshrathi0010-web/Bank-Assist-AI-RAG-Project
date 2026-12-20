# 03 · What qualifies as a source?

[Phase 2 plan](../phase-2-plan.md) · [Project guide](../README.md)

The catalog resembles an Excel sheet where each row represents one publication. Each publication can also have a list of topics and a smaller list of relevant sections. [Open the actual data](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/blob/54e35f033f0c33028e14ee4f0cb195f6f49f5822/data/sources.json) and compare S1 with S2.

Python annotations document expected types. Pydantic checks the data against those annotations when we use its validation methods. The distinction matters because ordinary Python function hints alone do not enforce values.

Each table uses the line numbers of version `54e35f0`. Blank lines separate blocks. Read the linked source for the original indentation.

## [bankassist/catalog.py](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/blob/54e35f033f0c33028e14ee4f0cb195f6f49f5822/bankassist/catalog.py)

### Shared definitions

| Line | Code | What it does |
| ---: | --- | --- |
| 1 | `"""The checked-in register is the only source of download destinations."""` | State the rule for the collector's download destinations. |
| 3 | `from pathlib import Path` | Use Path to locate two data locations. |
| 4 | `from typing import Literal, Self` | Literal restricts a field to named values. Self describes a method returning its own model type. |
| 5 | `from urllib.parse import urlsplit` | Split a URL into components before checking its host. |
| 7 | `from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator` | Import the Pydantic model base, configuration, field constraints, whole-list validator and model-level validation decorator. |
| 9 | `ROOT = Path(__file__).resolve().parent.parent` | Go up from this file to its package folder, then to the project root. |
| 10 | `CATALOG = ROOT / "data" / "sources.json"` | Point at the JSON file tracked by Git. |
| 11 | `STORE = ROOT / "data" / "local"` | Point at the generated local data, which the project ignores in Git. |
| 12 | `Topic = Literal["upi", "atm", "cards", "fraud", "kyc"]` | Declare the five supported topics. The same type also constrains API filters. |
| 13 | `Publisher = Literal["RBI", "NPCI", "SBI"]` | Declare the three publishers recognised in this snapshot. |
| 14 | `HOSTS = {` | Begin the mapping from each publisher to its permitted hostnames. |
| 15 | `"RBI": {"rbi.org.in", "www.rbi.org.in", "rbidocs.rbi.org.in"},` | Allow the named RBI hosts. Exact set membership matters. |
| 16 | `"NPCI": {"www.npci.org.in"},` | Identify the NPCI host. |
| 17 | `"SBI": {"sbi.bank.in"},` | Identify the SBI host. |
| 18 | `}` | End the mapping. |

### A section inside a publication

| Line | Code | What it does |
| ---: | --- | --- |
| 21 | `class Section(BaseModel):` | Define the shape of a relevant section. |
| 22 | `model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)` | Reject extra fields, prevent normal field reassignment and strip whitespace around strings. |
| 23 | `locator: str = Field(min_length=1)` | Require a location, such as a PDF page and row. |
| 24 | `subject: str = Field(min_length=1)` | Require a brief description of what the section covers. |

### The complete record

| Line | Code | What it does |
| ---: | --- | --- |
| 27 | `class Source(BaseModel):` | Define the model for a publication. |
| 28 | `model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)` | Apply the same checks as for the smaller section object. |
| 29 | `id: str = Field(pattern=r"^S[1-9][0-9]*$")` | Require an uppercase S followed by a positive integer without leading zeros. S1 passes and S01 fails. |
| 30 | `publisher: Publisher` | Require one of the declared publishers. |
| 31 | `title: str = Field(min_length=1)` | Require a title that is nonempty after trimming. |
| 32 | `edition: str = Field(min_length=1)` | Require edition text. It is a description and does not prove the applicable date. |
| 33 | `topics: tuple[Topic, ...] = Field(min_length=1)` | Require at least one valid topic. The ellipsis permits any number of items in the tuple. |
| 34 | `url: str` | Store the address as text. The custom check below examines it. |
| 35 | `sha256: str \| None = Field(pattern="^[a-f0-9]{64}$")` | Accept a null digest or 64 lowercase hexadecimal characters. The field itself must be supplied. |
| 36 | `pages: int \| None = Field(ge=1, le=250)` | Accept a null page count or a count between 1 and 250 inclusive. |
| 37 | `review_status: Literal["candidate"]` | Restrict every record to candidate status so this schema cannot mark anything approved. |
| 38 | `scope_note: str = Field(min_length=1)` | Require a note explaining how to interpret the source. |
| 39 | `sections: tuple[Section, ...] = Field(min_length=1)` | Require one or more Section records, each validated using lines 21-24. |

### Cross-field checks

| Line | Code | What it does |
| ---: | --- | --- |
| 41 | `@model_validator(mode="after")` | Register a check to run after individual fields are valid. |
| 42 | `def check_source(self) -> Self:` | This method receives a constructed model and must return it on success. |
| 43 | `parts = urlsplit(self.url)` | Separate scheme, network location, path, query and fragment. |
| 44 | `if parts.scheme != "https" or parts.netloc not in HOSTS[self.publisher] or parts.fragment:` | Check for HTTPS, an exact approved network location for this publisher and no nonempty fragment. |
| 45 | `raise ValueError("Use a direct HTTPS URL on the issuer's official host")` | Raise an error for a mismatch. An https address alone would not identify the correct publisher. |
| 46 | `if (self.sha256 is None) != (self.pages is None):` | Compare two true-or-false results. Different results mean that exactly one of the two required snapshot fields is missing. |
| 47 | `raise ValueError("A snapshot requires both a digest and a page count")` | Explain the incomplete pair. Both fields may be null on a reference-only entry. |
| 48 | `if len(self.topics) != len(set(self.topics)):` | Compare the total number of topics with the size of their unique set. |
| 49 | `raise ValueError("Duplicate topic")` | Reject repeated topics rather than counting them twice. |
| 50 | `return self` | Return the validated object. |

### Checks across the whole file

| Line | Code | What it does |
| ---: | --- | --- |
| 53 | `def read_catalog(path: Path = CATALOG) -> tuple[Source, ...]:` | Read the default catalog, or a different path supplied by a test. |
| 54 | `items = TypeAdapter(tuple[Source, ...]).validate_json(path.read_bytes())` | Read the file bytes, parse JSON and validate every element as a Source. Return a tuple of model objects. |
| 55–56 | `if not items:`<br>`raise ValueError("Empty source register")` | Reject an empty register so a successful startup cannot hide missing source data. |
| 57 | `for field in ("id", "url", "sha256"):` | Examine the three fields that must be unique across records. |
| 58 | `vals = [getattr(item, field) for item in items if getattr(item, field) is not None]` | Read the named attribute on each object and ignore null values. This permits multiple link-only documents. |
| 59 | `if len(vals) != len(set(vals)):` | Compare list size with unique set size for that field. |
| 60 | `raise ValueError(f"Duplicate {field} in source register")` | Identify which field contains a repeated value. |
| 61 | `return items` | Return the complete validated tuple. |

## Try it

Compare S1 with S2. A pinned entry has a digest and a page count. A link-only entry has null for both. If a reviewer adds only a page count to S2, line 46 detects the mismatch. Which line rejects a duplicate S1 ID even when the URL has changed? The file-wide comparison on lines 57–60.

[Previous lesson](02-commands.md) · [Back to the plan](../phase-2-plan.md) · [Next lesson](04-collection.md)
