import asyncio

import httpx
import pytest

from bankassist.__main__ import main
from bankassist.api import create_app
from bankassist.catalog import read_catalog


def test_catalog_api():
    async def exercise():
        transport = httpx.ASGITransport(app=create_app())
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            health = (await client.get("/health")).json()
            assert health["registered"] == len(read_catalog())
            assert health["mode"] == "research"
            result = await client.get("/v1/sources?publisher=RBI&topic=cards")
            entries = result.json()
            assert entries and all(
                "cards" in s["topics"] and s["publisher"] == "RBI" for s in entries
            )
            assert (await client.get("/v1/sources/S1")).json()["id"] == "S1"
            assert (await client.get("/v1/sources/S999")).status_code == 404
            assert (await client.get("/v1/sources?topic=loan")).status_code == 422
            assert (await client.post("/v1/sources")).status_code == 405
            assert (await client.get("/docs")).status_code == 200
            assert (await client.get("/openapi.json")).status_code == 200

    asyncio.run(exercise())


def test_catalog_cli(capsys):
    assert main(["catalog"]) == 0
    assert "RBI" in capsys.readouterr().out


@pytest.mark.parametrize(
    "args",
    [
        ["collect", "--source", "bad"],
        ["collect", "--refresh", "--offline"],
        ["find", " "],
    ],
)
def test_cli_rejects_invalid_arguments(args):
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 2
