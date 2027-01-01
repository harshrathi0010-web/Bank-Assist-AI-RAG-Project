"""Only validated selectors cross from the chat into a training complaint."""

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..lab.intake import Language
from ..platform.store import TrainingBank


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Start(Payload):
    language: Language = "en"


class Revision(Payload):
    session_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    version: int = Field(ge=1, le=2**31 - 1)


class Message(Revision):
    text: str | None = Field(default=None, min_length=1, max_length=500, repr=False)
    choice: str | None = Field(default=None, pattern=r"^[a-z_-]{1,30}$")

    @model_validator(mode="after")
    def one_answer(self):
        if (self.text is None) == (self.choice is None):
            raise ValueError("Send a message or a choice")
        return self


class SourceCheck(Revision):
    training_bank: TrainingBank


class Feedback(Revision):
    helpful: bool


class Escalate(Revision):
    confirm: bool
    training_bank: TrainingBank | None = None

    @model_validator(mode="after")
    def require_confirmation(self):
        if not self.confirm:
            raise ValueError("Explicit confirmation required")
        return self
