"""Small common SQL surface for SQLite and optional PostgreSQL 16+."""

import sqlite3
from contextlib import contextmanager


class StorageError(Exception):
    """Hide backend details, including credentials, from HTTP and CLI errors."""


class Database:
    def __init__(self, path, dsn=None):
        self.path = path
        self.dsn = dsn
        if dsn is not None:
            if not dsn.startswith(("postgres://", "postgresql://")):
                raise StorageError("Set BANKASSIST_DATABASE_URL to a PostgreSQL URL.")
            try:
                import psycopg
                from psycopg.rows import dict_row
            except ImportError:
                raise StorageError("Install requirements-postgres.txt for PostgreSQL.") from None
            self.driver = psycopg
            self.rows = dict_row
        else:
            path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def transaction(self, *, write=False):
        if self.dsn is None:
            db = sqlite3.connect(self.path, timeout=4)
            try:
                db.row_factory = sqlite3.Row
                db.execute("PRAGMA foreign_keys=ON")
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield db
                db.commit()
            finally:
                db.close()
            return

        try:
            with self.driver.connect(self.dsn, row_factory=self.rows, connect_timeout=5) as conn:
                if write:
                    # Match SQLite's single-writer semantics, including least-load
                    # assignment and duplicate detection. Never hold across inference.
                    conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
                    conn.execute("SET LOCAL lock_timeout = '4s'")
                    conn.execute("SELECT pg_advisory_xact_lock(73419026)")
                else:
                    conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
                yield Postgres(conn)
        except self.driver.Error:
            raise StorageError(
                "PostgreSQL unavailable. Check the database and configuration."
            ) from None


class Postgres:
    def __init__(self, connection):
        self.connection = connection

    def execute(self, statement, params=()):
        # Only static SQL with positional placeholders uses this adapter.
        return self.connection.execute(statement.replace("?", "%s"), params)
