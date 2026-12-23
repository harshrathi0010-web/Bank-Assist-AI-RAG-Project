"""A local synthetic review desk, separate from the read-only catalog API."""

from functools import partial
from pathlib import Path
from threading import Lock, Thread

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from ..lab import ROOT, _retrieve
from ..lab.intake import PROMPTS
from ..lab.wording import choose
from ..policy.complaints import Complaint, assess
from ..policy.lookup import locate
from .templates import URGENT
from .workflow import Action, Desk, Publication, RequestDraft, Role

STATIC = Path(__file__).parent / "static"


def new_desk() -> Desk:
    # Local Qdrant holds an exclusive file lock. Urgent paths never acquire this lock.
    serial = Lock()

    def retrieve(query):
        with serial:
            try:
                return _retrieve(query)
            except Exception as exc:
                raise RuntimeError("Local search unavailable") from exc

    return Desk(retrieve, partial(choose, ROOT))


def credential(request: Request) -> str:
    value = request.headers.get("authorization", "")
    if not value.startswith("Bearer ") or not value.isascii():
        raise HTTPException(401, "Open a role link from your terminal.")
    return value[7:]


def create_app(desk: Desk, *, lookup=locate) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.middleware("http")
    async def local(request: Request, call_next):
        origin = request.headers.get("origin")
        if origin and origin != "http://" + request.headers.get("host", ""):
            return JSONResponse({"detail": "Use the local desk."}, status_code=403)
        response = await call_next(request)
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": (
                    "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
                    "form-action 'none'; connect-src 'self'"
                ),
            }
        )
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        # Never reflect input values in validation errors.
        return JSONResponse({"detail": "Use only the supplied training options."}, status_code=422)

    @app.get("/")
    def home():
        return FileResponse(STATIC / "desk.html")

    @app.get("/desk.css")
    def css():
        return FileResponse(STATIC / "desk.css", media_type="text/css")

    @app.get("/desk.js")
    def javascript():
        return FileResponse(STATIC / "desk.js", media_type="text/javascript")

    @app.get("/intake.js")
    def intake_js():
        return FileResponse(STATIC / "intake.js", media_type="text/javascript")

    token = Depends(credential)

    @app.post("/api/login")
    def login(key: str = token):
        return desk.login(key)

    @app.post("/api/logout")
    def logout(key: str = token):
        with desk.lock:
            desk.sessions.pop(key, None)
        return {"status": "closed"}

    @app.get("/api/workspace")
    def workspace(key: str = token):
        return {**desk.overview(key), "prompts": PROMPTS, "urgent": URGENT}

    @app.post("/api/intake")
    def intake(message: Complaint, key: str = token):
        # The case and its answers exist in the request only. Never create an
        # approvable ticket from an unapproved PDF citation.
        with desk.lock:
            session = desk.session(key, "executive")
            session.intake_generation += 1
            turn = session.intake_generation
        result = assess(message, lookup)
        with desk.lock:
            session = desk.session(key, "executive")
            if turn != session.intake_generation:
                raise HTTPException(409, "Another intake request replaced this one.")
        return result

    @app.post("/api/prepare")
    def prepare(message: RequestDraft, key: str = token):
        return desk.prepare(key, message)

    @app.post("/api/action")
    def act(message: Action, key: str = token):
        return desk.act(key, message)

    @app.post("/api/handbook")
    def publish(message: Publication, key: str = token):
        return desk.publish(key, message)

    @app.post("/api/flags/{ref}/resolve")
    def resolve(ref: str, key: str = token):
        return desk.resolve(key, ref)

    return app


def _open_tab(url: str) -> None:
    import webbrowser

    try:
        if webbrowser.open_new_tab(url):
            return
    except (OSError, webbrowser.Error):
        pass
    print("Browser did not open. Use the complete private role link above.", flush=True)


def serve(port: int, *, open_role: Role | None = None):
    import uvicorn

    desk = new_desk()
    links = {role: f"http://127.0.0.1:{port}/#{key}" for role, key in desk.keys.items()}

    class LocalServer(uvicorn.Server):
        async def startup(self, sockets=None):
            await super().startup(sockets=sockets)
            if not self.started:
                return
            # Hand out keys only after our own loopback listener has bound successfully.
            print("BankAssist training desk | fictional cases only")
            print("Keep both links private. Stop with Ctrl+C.")
            for role, url in links.items():
                print(f"{role.title()}: {url}", flush=True)
            if open_role:
                print(f"Opening the {open_role} desk in your browser...", flush=True)
                Thread(target=_open_tab, args=(links[open_role],), daemon=True).start()
            else:
                print("On the welcome page, paste one complete link including the part after #.")

    config = uvicorn.Config(create_app(desk), host="127.0.0.1", port=port, access_log=False)
    server = LocalServer(config)
    # Match uvicorn.run when the operator stops the desk with Ctrl+C.
    try:
        server.run()
    except KeyboardInterrupt:
        pass
    if not server.started:
        raise SystemExit(uvicorn.config.STARTUP_FAILURE)
