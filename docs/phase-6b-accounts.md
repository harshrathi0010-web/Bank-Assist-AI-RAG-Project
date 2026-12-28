# Phase 6B · Accounts and complaint ownership

**28 December 2026 · Local training with fictional data.** No bank or identity provider is connected.

## The problem

Phase 6A gave everyone one of five fictional identities. Sharing a customer link shared that customer's entire history. A new user needs their own account and a way to return to the same complaints. An executive needs an assignment before seeing a complaint. An admin needs to grant access and remove it when a staff member leaves.

The new `accounts` command runs those three workspaces behind one sign-in page. Account mode uses its own database. The older `platform` command still opens the five-account demo. It cannot issue account sessions or open the new account database.

## Run it in PowerShell

Use your existing repository and virtual environment. If `git status` shows local changes, preserve those before switching. On a new checkout run `py -3.12 scripts\setup.py` after switching to create the virtual environment.

```powershell
git status --short
git fetch origin
git switch phase-6b-accounts
.\.venv\Scripts\python.exe -m bankassist accounts --init-admin localadmin --open
```

Use `--init-admin` once for each fresh database. Choose a unique training passphrase of 15–128 characters and type it twice in the terminal. Typing is hidden. Do not reuse a bank password. Use only fictional aliases. Usernames are case insensitive, start with a letter and allow 3–32 ASCII letters, digits, dots, underscores or hyphens. There is one local admin per database. Password recovery is pending.

On later runs, use only the following command.

```powershell
.\.venv\Scripts\python.exe -m bankassist accounts --open
```

Go to [the sign-in page](http://127.0.0.1:8030/) and leave the terminal running. If the port is busy, add `--port 8031`. Use Ctrl+C to stop. On Linux substitute `.venv/bin/python` for the Windows interpreter path. Optional `--qwen` still limits the local model to choosing from permitted wording. No model download is needed for accounts.

## Five-minute test

1. **Admin** · Sign in as `localadmin`. Under **Executives** select **Invite executive → Create code**. The code is shown once. Copy it privately. It expires after 15 minutes. Creating another code replaces the pending one.
2. **Executive** · Open a fresh blank tab, manually enter the same address and choose **Join with staff invitation**. Use a fictional alias, a new passphrase and the invitation code. The executive can now receive work. On the admin page, refresh to see the new team member.
3. **Customer** · In another fresh tab choose **Create customer account**. Try `ATM se paise nahi nikle` and confirm **No cash dispensed**. Use the sample date 15 December 2026 with authorisation, debit and domestic transaction confirmed. Submit and copy the ticket reference. A normal complaint created before any executive joins stays unassigned until an admin assigns it.
4. **Executive** · Refresh **My queue**, open the case and start review. Inspect the evidence, approve the suggested update and propose a resolution. If required facts are missing, the customer can use **Add details** on the same ticket.
5. **Customer** · Refresh the timeline. Confirm closure or reopen the complaint. Sign out and sign in again. Check **My Complaints** for the same reference. Another registered customer should see none of your tickets.
6. **Admin** · Pause the executive while they have an active complaint. Their next protected request should require sign-in. Their active complaints should appear under **Escalations**. Resuming requires a fresh login. Check **Account activity** for the last 30 account events.

Use new tabs instead of duplicating a tab. A duplicate may inherit the original tab's session identifier. Keep the three roles in separate browser profiles when demonstrating on a shared machine. This is a local exercise for one trusted operator.

## How the code runs

| Layer | Responsibility |
| --- | --- |
| [Command line](../bankassist/platform/cli.py) | Chooses storage and accepts the first admin passphrase at a private terminal prompt. No role links are printed. |
| [Sign-in page](../bankassist/platform/static/app.js) | Reads the server mode, displays registration or sign-in and loads the authorized workspace. |
| [Account endpoints](../bankassist/platform/account_routes.py) | Registers customers, redeems invitations, signs users in or out and handles passphrase changes. |
| [Identity service](../bankassist/platform/identity.py) | Validates credentials, checks invitations and bounds concurrent password work. Public registration has no role field. |
| [FastAPI app](../bankassist/platform/__init__.py) | Shares the existing complaint workflow while separating the two authentication modes. |
| [Store](../bankassist/platform/store.py) | Checks the member's current role, account generation and assignment. Records ticket history and account activity. |
| [Database](../bankassist/platform/database.py) | Runs transactions on SQLite or PostgreSQL. Both serialize writes. Slow model inference runs outside the transaction. |

### Why a ticket ID alone gives no access

Each successful sign-in issues a random one-hour session. The browser holds the credential in an HttpOnly, SameSite=Strict cookie. A different random identifier in tab storage selects the cookie. The server keeps session lookups in memory and applies same-origin checks. The database assigns an immutable member ID and role. Customer queries filter by owner ID. Executive queries filter by assignee ID. An inaccessible ticket returns 404. An admin can see all tickets.

A passphrase change increments the member's generation. Earlier sessions fail the next protected database check even if their original lifetime has time remaining. Changing the admin passphrase also cancels outstanding invitations. Staff suspension invalidates existing sessions and moves active tickets into the escalation queue in one transaction. Restarting the server ends sessions and discards pending drafts. Tickets, members and account events survive.

### Credential handling

The implementation uses Python's scrypt with a fresh random salt, N = 32768, r = 8 and p = 3. At most two password computations run together. A rolling one-minute budget limits repeated failures per username and overall work per process. The server stores only invitation digests and consumes each valid invitation in the transaction that creates the executive. The activity view shows account creation, successful sign-in, passphrase changes, invitations and staff availability changes. A complete security audit is still pending.

Design references include the OWASP guides for [password storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) and [session management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

## Storage choices

**SQLite** is the default on the 8 GB laptop. The account database is `data/local/platform/accounts.sqlite3`. The old demo stays in `data/local/platform/training.sqlite3`. Neither is committed to Git. No demo identity claims an account or an old ticket.

**PostgreSQL** is optional. Use a dedicated empty database with a role permitted to create its own tables. Install the optional [Psycopg driver](https://www.psycopg.org/psycopg3/docs/basic/install.html). Set `BANKASSIST_DATABASE_URL` for this process before launching the server. The example assumes a local PostgreSQL role and a separately configured password file. Use your actual local database and role names.

```powershell
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements-postgres.txt
$env:BANKASSIST_DATABASE_URL = "postgresql://bankassist@127.0.0.1:5432/bankassist_training"
.\.venv\Scripts\python.exe -m bankassist accounts --init-admin localadmin --open
```

On later PostgreSQL runs set the same variable and omit `--init-admin localadmin`. Keep credentials out of the repository, URLs in screenshots and shell history. A configured PostgreSQL connection failure stops startup. To return to SQLite, stop the server, run `Remove-Item Env:BANKASSIST_DATABASE_URL` and start account mode again. Changing the backend selects another dataset. It does not transfer existing accounts or tickets.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_accounts.py tests/test_platform.py
.\.venv\Scripts\python.exe -m pytest -q
```

[Account tests](../tests/test_accounts.py) use disposable SQLite databases by default. For PostgreSQL set `BANKASSIST_TEST_POSTGRES_URL` to a dedicated test database with permission to create schemas. The suite creates a random schema per integration case and removes only that schema at cleanup. The application connection variable is never used for these tests. [Database CI](../.github/workflows/accounts.yml) runs the same checks with an ephemeral PostgreSQL 16 service. Check the actual run result before treating that backend as verified.

## Remaining work before a pilot

Keep the server on loopback with fictional cases. The training server uses HTTP and in-memory sessions, an in-process attempt budget, one administrator and one pending staff invitation. There is no verified identity, account recovery or MFA. A public deployment needs a reviewed identity service, secure transport, protected storage and backups, defined retention, a durable audit process, independent access-control review, and tests for multiple workers and realistic loads. The Phase 5C PDF evidence workflow remains internal. No live banking action or public deployment is enabled.
