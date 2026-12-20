"""Read-only local register API. No live customer input or policy decisions."""

from fastapi import FastAPI, HTTPException

from .catalog import Publisher, Source, Topic, read_catalog


def create_app() -> FastAPI:
    sources = read_catalog()
    app = FastAPI(
        title="BankAssist AI | Research sources",
        version="0.1.0",
        description="Candidate evidence only. No customer data, account access or policy approval.",
    )

    @app.get("/health")
    def health() -> dict:
        return {
            "status": "ok",
            "mode": "research",
            "registered": len(sources),
            "pinned": sum(s.sha256 is not None for s in sources),
        }

    @app.get("/v1/sources")
    def list_sources(
        topic: Topic | None = None, publisher: Publisher | None = None
    ) -> list[Source]:
        """Filter candidate sources. A digest identifies a pinned revision, not local availability."""
        return [
            src
            for src in sources
            if (topic is None or topic in src.topics)
            and (publisher is None or publisher == src.publisher)
        ]

    @app.get("/v1/sources/{source_id}")
    def source_detail(source_id: str) -> Source:
        for src in sources:
            if src.id == source_id:
                return src
        raise HTTPException(status_code=404, detail="Unknown source")

    return app
