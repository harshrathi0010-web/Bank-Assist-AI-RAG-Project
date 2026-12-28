"""Registration, single-use staff invitations and bounded local password verification."""

import hashlib
import secrets
import time
from collections import deque
from threading import BoundedSemaphore, Lock

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .store import Actor, fail, require

_HASH_SLOTS = BoundedSemaphore(2)
_PREFIX = "scrypt-32768-8-3"
INVITE_SECONDS = 900


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    username: str = Field(pattern=r"^[a-zA-Z][a-zA-Z0-9_.-]{2,31}$")
    password: str = Field(min_length=15, max_length=128, repr=False)

    @field_validator("username")
    @classmethod
    def canonical(cls, value):
        return value.lower()

    @field_validator("password")
    @classmethod
    def valid_passphrase(cls, value):
        if not value.strip() or len(set(value)) == 1 or len(value.strip()) < 15:
            raise ValueError("Use a longer passphrase")
        return value


class Join(Credentials):
    invite: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$", repr=False)


class ChangePassword(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    current: str = Field(min_length=1, max_length=128, repr=False)
    replacement: str = Field(min_length=15, max_length=128, repr=False)

    @field_validator("replacement")
    @classmethod
    def check(cls, value):
        return Credentials.valid_passphrase(value)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def password_hash(password, salt=None):
    if not _HASH_SLOTS.acquire(blocking=False):
        fail("Sign-in is busy. Please retry shortly.", 429)
    try:
        salt = salt or secrets.token_hex(16)
        key = hashlib.scrypt(
            password.encode(),
            salt=bytes.fromhex(salt),
            n=32768,
            r=8,
            p=3,
            maxmem=64 * 1024 * 1024,
            dklen=32,
        )
        return f"{_PREFIX}${salt}${key.hex()}"
    finally:
        _HASH_SLOTS.release()


def matches(password, encoded):
    # Unknown usernames perform the same password work as registered accounts.
    if not encoded:
        password_hash(password)
        return False
    prefix, salt, _ = encoded.split("$")
    return prefix == _PREFIX and secrets.compare_digest(password_hash(password, salt), encoded)


class Throttle:
    """Bound work in this single-process training server, with a rolling one-minute window."""

    def __init__(self):
        self.attempts = deque()
        self.lock = Lock()

    def check(self, name):
        now = time.monotonic()
        with self.lock:
            while self.attempts and self.attempts[0][0] <= now - 60:
                self.attempts.popleft()
            if len(self.attempts) >= 50 or sum(n == name for _, n in self.attempts) >= 6:
                fail("Too many attempts. Wait one minute before retrying.", 429)
            self.attempts.append((now, name))

    def success(self, name):
        # Keep successful work in the global budget, but clear that user's failures.
        with self.lock:
            self.attempts = deque((stamp, None if n == name else n) for stamp, n in self.attempts)


class Accounts:
    def __init__(self, store):
        if not store.accounts:
            raise ValueError("Account mode requires dedicated storage")
        self.store = store
        self.throttle = Throttle()

    def initialized(self):
        with self.store.connect() as db:
            return bool(db.execute("SELECT id FROM members WHERE role='admin'").fetchone())

    def create(self, form, *, bootstrap=False):
        role = "admin" if bootstrap else "executive" if isinstance(form, Join) else "customer"
        self.throttle.check(form.username)
        encoded = password_hash(form.password)
        key = "u_" + secrets.token_hex(16)
        with self.store.connect(write=True) as db:
            if bootstrap:
                if db.execute("SELECT id FROM members WHERE role='admin'").fetchone():
                    fail("An admin already exists.")
            elif role == "executive":
                used = db.execute(
                    "DELETE FROM invites WHERE digest=? AND expires>?",
                    (digest(form.invite), int(time.time())),
                )
                if used.rowcount != 1:
                    fail("This invitation is invalid or expired.", 400)
            inserted = db.execute(
                "INSERT INTO members(id,role,name,password_hash) VALUES(?,?,?,?) ON CONFLICT(name) DO NOTHING",
                (key, role, form.username, encoded),
            )
            if inserted.rowcount != 1:
                fail("Choose another username or sign in.")
            if role == "executive":
                db.execute("INSERT INTO staff(id,active) VALUES(?,1)", (key,))
            self.store.audit(db, key, role.title() + " account created")
        self.throttle.success(form.username)
        return Actor(key, role, form.username, 1)

    def invite(self, actor, *, cancel=False):
        require(actor, "admin")
        with self.store.connect(actor, write=True) as db:
            db.execute("DELETE FROM invites")
            if cancel:
                self.store.audit(db, actor.id, "Pending invitation cancelled")
                return {"cancelled": True}
            code = secrets.token_urlsafe(32)
            db.execute(
                "INSERT INTO invites(digest,expires,created_by) VALUES(?,?,?)",
                (digest(code), int(time.time()) + INVITE_SECONDS, actor.id),
            )
            self.store.audit(db, actor.id, "Executive invitation issued")
            return {"invite": code, "valid_seconds": INVITE_SECONDS}

    def authenticate(self, form):
        self.throttle.check(form.username)
        with self.store.connect() as db:
            row = db.execute("SELECT * FROM members WHERE name=?", (form.username,)).fetchone()
        if not matches(form.password, row["password_hash"] if row else None):
            fail("Unable to sign in. Check your username and passphrase.", 401)
        actor = Actor(row["id"], row["role"], row["name"], row["generation"])
        with self.store.connect(actor, write=True) as db:
            self.store.audit(db, actor.id, "Signed in")
        self.throttle.success(actor.name)
        return actor

    def change_password(self, actor, form):
        self.throttle.check(actor.name)
        with self.store.connect(actor) as db:
            row = db.execute("SELECT password_hash FROM members WHERE id=?", (actor.id,)).fetchone()
        if not matches(form.current, row["password_hash"]) or form.current == form.replacement:
            fail("Check your current passphrase and choose a different new one.", 400)
        encoded = password_hash(form.replacement)
        with self.store.connect(actor, write=True) as db:
            db.execute(
                "UPDATE members SET password_hash=?,generation=generation+1 WHERE id=?",
                (encoded, actor.id),
            )
            if actor.role == "admin":
                db.execute("DELETE FROM invites")
            self.store.audit(db, actor.id, "Passphrase changed")
        self.throttle.success(actor.name)
