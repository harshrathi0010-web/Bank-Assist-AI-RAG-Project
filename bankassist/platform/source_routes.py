"""Authenticated staff workflow for internal PDF evidence."""

from datetime import date
from typing import Annotated, Literal

from fastapi import Depends, Response
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from ..policy.evidence import Fingerprint
from . import customer_sources
from . import source_registry as registry
from .account_routes import session_key
from .store import TrainingBank, fail, require


def iso_day(value: str):
    if date.fromisoformat(value).isoformat() != value:
        raise ValueError("Expected YYYY-MM-DD")
    return value


Day = Annotated[str, Field(min_length=10, max_length=10), AfterValidator(iso_day)]


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    item: str = Field(pattern=r"^S[1-9][0-9]*:[a-zA-Z0-9()_-]+$", max_length=80)
    seq: int = Field(ge=0, lt=2**31 - 1)
    revision: Fingerprint


class Verified(Selection):
    compared: bool

    @model_validator(mode="after")
    def comparison(self):
        if not self.compared:
            raise ValueError("Compare the passage and shared conditions with the PDF first.")
        return self


class Submission(Verified):
    action: Literal["submit"]
    bank: TrainingBank
    valid_from: Day
    valid_to: Day
    review_until: Day

    @model_validator(mode="after")
    def ordered(self):
        if self.valid_from > self.valid_to:
            raise ValueError("The incident window is reversed.")
        return self


class Approval(Verified):
    action: Literal["approve"]


class Closure(Selection):
    action: Literal["reject", "retire"]
    reason: Literal["transcription", "scope", "replaced", "withdrawn", "recheck"]


class Release(Selection):
    change: int = Field(ge=0, lt=2**31 - 1)
    fingerprint: Fingerprint
    enabled: bool
    reviewed: bool = False

    @model_validator(mode="after")
    def verify_wording(self):
        if self.enabled and not self.reviewed:
            raise ValueError("Review the customer wording before publishing.")
        return self


class Check(Selection):
    bank: TrainingBank
    incident: Day


Command = Annotated[Submission | Approval | Closure, Field(discriminator="action")]


def routes(app, store, access, library):
    with store.connect(write=True) as db:
        db.execute(registry.SCHEMA)
        db.execute(customer_sources.SCHEMA)

    def staff(key):
        actor = access.user(key)
        if actor.role not in ("executive", "admin"):
            fail("Staff accounts only.", 403)
        # Reject revoked or paused accounts before doing any PDF work.
        with store.connect(actor):
            pass
        return actor

    token = Depends(session_key)

    @app.get("/v1/source-reviews")
    def reviews(key: str = token):
        staff(key)
        items, issues = library.scan()
        with store.connect(access.user(key)) as db:
            result = registry.listing(db, items, issues)
            for row in result["items"]:
                if row["status"] == "approved":
                    row["release"] = customer_sources.publication(
                        db, row["item"], row["history"][0], items.get(row["item"])
                    )
            return result

    @app.post("/v1/source-reviews/release")
    def release(form: Release, key: str = token):
        actor = staff(key)
        require(actor, "admin")
        evidence = library.scan()[0].get(form.item) if form.enabled else None
        with store.connect(access.user(key), write=True) as db:
            return customer_sources.set_release(db, actor, form, evidence)

    @app.get("/v1/source-reviews/pdf/{checksum}")
    def pdf(checksum: Fingerprint, key: str = token):
        staff(key)
        data = library.pdf(checksum)
        staff(key)
        return Response(
            data,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="source-{checksum[:12]}.pdf"'},
        )

    @app.post("/v1/source-reviews")
    def decide(form: Command, key: str = token):
        actor = staff(key)
        require(actor, "executive" if form.action == "submit" else "admin")
        # Closing a decision must still work when all PDF files are missing.
        evidence = None
        if form.action in ("submit", "approve"):
            items, _ = library.scan()
            evidence = items.get(form.item)
        with store.connect(access.user(key), write=True) as db:
            return registry.append(db, actor, form, evidence)

    @app.post("/v1/source-reviews/check")
    def check(form: Check, key: str = token):
        staff(key)
        items, _ = library.scan()
        with store.connect(access.user(key)) as db:
            reason = registry.match(db, items.get(form.item), form)
            return {"eligible": reason == "eligible", "reason": reason, "customer_ready": False}
