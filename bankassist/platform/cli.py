"""Local account mode. No credentials in command arguments or committed settings."""

import getpass
import os
import sqlite3
import sys
import warnings

from fastapi import HTTPException
from pydantic import ValidationError

from . import DATABASE, serve
from .database import StorageError
from .identity import Accounts, Credentials
from .store import Store


def bootstrap(accounts, username):
    if accounts.initialized():
        raise StorageError("Admin already exists. Run accounts --open.")
    if not sys.stdin.isatty():
        raise StorageError("Use an interactive terminal to create the admin.")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        first = getpass.getpass("New admin passphrase (15-128 characters): ")
        if first != getpass.getpass("Repeat passphrase: "):
            raise StorageError("Passphrases did not match.")
    accounts.create(Credentials(username=username, password=first), bootstrap=True)
    print("Admin created. Use the same username and passphrase to sign in.")


def run(options):
    try:
        dsn = os.environ.get("BANKASSIST_DATABASE_URL")
        store = Store(DATABASE.with_name("accounts.sqlite3"), accounts=True, dsn=dsn)
        accounts = Accounts(store)
        if options.init_admin:
            bootstrap(accounts, options.init_admin)
            if not options.open:
                return 0
        print("Account storage:", "PostgreSQL" if dsn else "local SQLite")
        serve(
            options.port,
            options.open,
            qwen=options.qwen,
            accounts=accounts,
            chat_search=options.chat_search,
        )
        return 0
    except StorageError as exc:
        message = str(exc)
    except (sqlite3.Error, OSError):
        message = "Cannot open local storage or start the service."
    except ValidationError:
        message = "Use a 3-32 character username starting with a letter and a 15-128 character passphrase."
    except HTTPException as exc:
        message = exc.detail
    except (EOFError, getpass.GetPassWarning, KeyboardInterrupt):
        message = "Admin setup cancelled. Use a private interactive terminal."
    print(f"accounts: {message}", file=sys.stderr)
    return 1
