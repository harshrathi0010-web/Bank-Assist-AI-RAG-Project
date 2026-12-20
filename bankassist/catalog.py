"""The checked-in register is the only source of download destinations."""

from pathlib import Path
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "data" / "sources.json"
STORE = ROOT / "data" / "local"
Topic = Literal["upi", "atm", "cards", "fraud", "kyc"]
Publisher = Literal["RBI", "NPCI", "SBI"]
HOSTS = {
    "RBI": {"rbi.org.in", "www.rbi.org.in", "rbidocs.rbi.org.in"},
    "NPCI": {"www.npci.org.in"},
    "SBI": {"sbi.bank.in"},
}


class Section(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)
    locator: str = Field(min_length=1)
    subject: str = Field(min_length=1)


class Source(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)
    id: str = Field(pattern=r"^S[1-9][0-9]*$")
    publisher: Publisher
    title: str = Field(min_length=1)
    edition: str = Field(min_length=1)
    topics: tuple[Topic, ...] = Field(min_length=1)
    url: str
    sha256: str | None = Field(pattern="^[a-f0-9]{64}$")
    pages: int | None = Field(ge=1, le=250)
    review_status: Literal["candidate"]
    scope_note: str = Field(min_length=1)
    sections: tuple[Section, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def check_source(self) -> Self:
        parts = urlsplit(self.url)
        if parts.scheme != "https" or parts.netloc not in HOSTS[self.publisher] or parts.fragment:
            raise ValueError("Use a direct HTTPS URL on the issuer's official host")
        if (self.sha256 is None) != (self.pages is None):
            raise ValueError("A snapshot requires both a digest and a page count")
        if len(self.topics) != len(set(self.topics)):
            raise ValueError("Duplicate topic")
        return self


def read_catalog(path: Path = CATALOG) -> tuple[Source, ...]:
    items = TypeAdapter(tuple[Source, ...]).validate_json(path.read_bytes())
    if not items:
        raise ValueError("Empty source register")
    for field in ("id", "url", "sha256"):
        vals = [getattr(item, field) for item in items if getattr(item, field) is not None]
        if len(vals) != len(set(vals)):
            raise ValueError(f"Duplicate {field} in source register")
    return items
