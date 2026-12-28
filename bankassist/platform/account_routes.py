"""Browser account endpoints. Separate session cookies let demo users use separate tabs."""

import re

from fastapi import FastAPI, Request, Response

from .identity import ChangePassword, Credentials, Join, digest
from .store import fail


def cookie_name(request: Request):
    tab = request.headers.get("x-bankassist-tab", "")
    if not re.fullmatch("[a-f0-9]{32}", tab):
        fail("Open the sign-in page in this tab.", 401)
    return "ba_" + tab


def session_key(request: Request):
    name = cookie_name(request)
    raw = request.cookies.get(name, "")
    if not raw:
        fail("Please sign in.", 401)
    return digest(name + ":" + raw)


def routes(app: FastAPI, accounts, access):
    def begin(request, response, actor):
        name = cookie_name(request)
        if request.cookies.get(name):
            access.revoke(session_key(request))
        raw = access.issue(actor, name)
        response.set_cookie(
            name,
            raw,
            httponly=True,
            samesite="strict",
            max_age=3600,
            path="/v1",
            secure=request.url.scheme == "https",
        )
        return {"signed_in": True}

    def end(request, response):
        name = cookie_name(request)
        access.revoke(session_key(request))
        response.delete_cookie(name, path="/v1", httponly=True, samesite="strict")
        return {"signed_out": True}

    @app.post("/v1/register")
    def register(request: Request, response: Response, form: Credentials):
        cookie_name(request)
        return begin(request, response, accounts.create(form))

    @app.post("/v1/join")
    def join(request: Request, response: Response, form: Join):
        cookie_name(request)
        return begin(request, response, accounts.create(form))

    @app.post("/v1/login")
    def login_user(request: Request, response: Response, form: Credentials):
        cookie_name(request)
        return begin(request, response, accounts.authenticate(form))

    @app.post("/v1/logout")
    def logout(request: Request, response: Response):
        return end(request, response)

    @app.post("/v1/password")
    def update_password(request: Request, response: Response, form: ChangePassword):
        accounts.change_password(access.user(session_key(request)), form)
        return end(request, response)

    @app.post("/v1/invitations")
    def invitation(request: Request):
        return accounts.invite(access.user(session_key(request)))

    @app.post("/v1/invitations/cancel")
    def cancel(request: Request):
        return accounts.invite(access.user(session_key(request)), cancel=True)
