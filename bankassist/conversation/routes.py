"""One ephemeral conversation per authenticated customer session."""

import time
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass, field
from threading import Lock
from uuid import uuid4

from fastapi import Depends

from ..platform import customer_sources
from ..platform.account_routes import session_key
from ..platform.store import fail, require
from .context_builder import context
from .dialogue import REFER, Dialogue
from .escalation import allow_scope, preview
from .schemas import Escalate, Feedback, Message, SourceCheck, Start
from .validator import valid

TTL = 20 * 60
HISTORY = 24


@dataclass
class Conversation:
    dialogue: Dialogue
    lock: Lock = field(default_factory=Lock, repr=False)
    id: str = field(default_factory=lambda: uuid4().hex)
    submission: str = field(default_factory=lambda: str(uuid4()))
    version: int = 1
    updated: float = field(default_factory=time.monotonic)
    turns: list = field(default_factory=list)
    ticket: str | None = None
    helpful: bool | None = None

    @property
    def last(self):
        return self.turns[-1]["reply"] if self.turns else {}

    def view(self, docs):
        turns = deepcopy(self.turns)
        for turn in turns:
            citation = turn["reply"].get("citation")
            if citation:
                current = docs.get(citation["id"])
                if (
                    not current
                    or not current["active"]
                    or current["version"] != citation["revision"]
                ):
                    turn["reply"] = {"route": "refer", "message": self.dialogue.say(REFER)}
        return {
            "session_id": self.id,
            "version": self.version,
            "language": self.dialogue.language,
            "turns": turns,
            "facts": self.dialogue.summary(),
            "ticket": self.ticket,
            "can_select_bank": not self.ticket and allow_scope(self.dialogue),
            "helpful": self.helpful,
            "preview": preview(self.dialogue)
            if self.last.get("route") in ("guide", "refer", "urgent")
            else None,
        }


def routes(app, store, access, pipeline, complaint, library):
    chats = access.chats
    lock = access.lock
    token = Depends(session_key)

    def current(key):
        actor = access.user(key)
        require(actor, "customer")
        with store.connect(actor) as db:
            return actor, store.documents(db)

    def owned(key, identifier):
        chat = chats.get(key)
        if chat and time.monotonic() - chat.updated >= TTL:
            del chats[key]
            chat = None
        if not chat or chat.id != identifier:
            fail("Chat unavailable. Start a new chat.", 404)
        return chat

    @contextmanager
    def locked(key, identifier):
        # The registry is shared with authentication. Never hold its lock while
        # waiting for another request, a database connection or inference.
        with lock:
            chat = owned(key, identifier)
        with chat.lock:
            with lock:
                owned(key, identifier)
            yield chat

    def check(chat, form):
        if chat.version != form.version or chat.ticket:
            fail("This chat has changed. Reopen Support chat to see the latest step.")

    @app.post("/v1/chat/sessions")
    def start(form: Start, key: str = token):
        _, documents = current(key)
        chat = Conversation(Dialogue(form.language))
        with lock:
            access.expire()
            if key not in access.sessions:
                fail("Session ended. Please sign in again.", 401)
            # One entry per session. Access.issue already caps active sessions.
            chats[key] = chat
        return chat.view(documents)

    @app.get("/v1/chat/{session_id}")
    def lookup(session_id: str, key: str = token):
        _, docs = current(key)
        with locked(key, session_id) as chat:
            return chat.view(docs)

    @app.post("/v1/chat/messages")
    def send(form: Message, key: str = token):
        _, docs = current(key)
        with locked(key, form.session_id) as chat:
            check(chat, form)
            finished = chat.last.get("route") in {"guide", "urgent", "refer"}
            choices = {item["value"]: item["label"] for item in chat.last.get("choices", [])}
            if form.choice and form.choice not in choices:
                fail("Please select one of the current answers.", 422)
            dialogue = deepcopy(chat.dialogue)
        # Neither the session lock nor a database transaction spans model work.
        reply = dialogue.advance(form.text, form.choice)
        if finished and reply["route"] not in {"urgent", "blocked"}:
            fail("This conversation is complete. Start a new chat for another problem.")
        if reply["route"] == "ready":
            reply = pipeline.answer(dialogue, docs)
        elif reply["route"] == "blocked":
            # Avoid exposing or recording blocked input, and keep the prior question.
            with locked(key, form.session_id) as chat:
                check(chat, form)
                return {**chat.view(docs), "blocked": reply["message"]}
        _, latest = current(key)
        with locked(key, form.session_id) as chat:
            check(chat, form)
            citation = reply.get("citation")
            if citation and docs.get(citation["id"]) != latest.get(citation["id"]):
                reply = dialogue.refer()
            chat.dialogue = dialogue
            chat.version += 1
            chat.updated = time.monotonic()
            chat.turns.append(
                {"version": chat.version, "selection": choices.get(form.choice), "reply": reply}
            )
            chat.turns = chat.turns[-HISTORY:]
            if reply["route"] == "urgent":
                chat.helpful = None
            return chat.view(latest)

    @app.post("/v1/chat/source")
    def source(form: SourceCheck, key: str = token):
        # A check is read-only. Never persist the public response in chat history,
        # the ticket or browser storage, where a later withdrawal could be missed.
        actor, docs = current(key)
        with locked(key, form.session_id) as chat:
            check(chat, form)
            if chat.last.get("route") != "guide" or not allow_scope(chat.dialogue):
                fail("Confirm an eligible payment issue before checking a source.")
            dialogue = deepcopy(chat.dialogue)
            guide = chat.last["citation"]
            message = chat.last["message"]

        def active(documents):
            article = context(dialogue, [guide["id"]], documents)
            return article and article.citation() == guide and valid(article, message, documents)

        def snapshot(spec):
            items, _ = library.scan()
            with store.connect(access.user(key)) as db:
                if not active(store.documents(db)):
                    return None
                return customer_sources.eligible(
                    db, items, spec, form.training_bank, dialogue.facts["incident"]
                )

        result = None
        if active(docs):
            result = customer_sources.answer(
                pipeline.search, dialogue.issue, dialogue.language, snapshot
            )
        # A concurrent new chat, escalation, urgent message or logout invalidates the result.
        with locked(key, form.session_id) as chat:
            check(chat, form)
            current_actor = access.user(key)
            if current_actor != actor:
                fail("Session ended. Please sign in again.", 401)
            if not result:
                return {"status": "withheld"}
            return {"status": "cited", **result}

    @app.post("/v1/chat/feedback")
    def feedback(form: Feedback, key: str = token):
        actor, docs = current(key)
        with locked(key, form.session_id) as chat:
            check(chat, form)
            if chat.last.get("route") != "guide" or chat.helpful is not None:
                fail("Feedback is available once per guided answer.")
            with store.connect(actor, write=True) as db:
                docs = store.documents(db)
                if chat.view(docs)["turns"][-1]["reply"]["route"] != "guide":
                    fail("This guidance has changed. Start a new chat.")
                db.execute(
                    "INSERT INTO chat_feedback(id,helpful) VALUES(?,?)",
                    (uuid4().hex, int(form.helpful)),
                )
            chat.helpful = form.helpful
            chat.updated = time.monotonic()
            chat.version += 1
            return chat.view(docs)

    @app.post("/v1/chat/escalate")
    def escalate(form: Escalate, key: str = token):
        actor, docs = current(key)
        with locked(key, form.session_id) as chat:
            if chat.ticket:
                return chat.view(docs)
            check(chat, form)
            if chat.last.get("route") not in {"guide", "refer", "urgent"}:
                fail("Finish the current question before opening a complaint.")
            data = complaint(submission=chat.submission, **preview(chat.dialogue))
            if form.training_bank is not None and not allow_scope(chat.dialogue):
                fail("This conversation cannot request an evidence preview.", 422)
            chat.ticket = store.create(actor, data, training_bank=form.training_bank)
            chat.updated = time.monotonic()
            chat.version += 1
            return chat.view(docs)
