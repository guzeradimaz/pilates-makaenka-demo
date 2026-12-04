import asyncio

from aiohttp.test_utils import TestClient, TestServer

from app.api import build_app


def test_schedule_and_config(cfg, repo):
    async def go():
        async with TestClient(TestServer(build_app(cfg, repo))) as c:
            r = await c.get("/health")
            assert (await r.json())["ok"] is True
            data = await (await c.get("/api/schedule?days=7")).json()
            tue = next(s for s in data["sessions"] if s["start"] == "2026-12-08T19:00")
            assert tue["left"] == 2 and tue["seats"] == 6
            assert (await c.get("/api/schedule?days=x")).status == 400
            conf = await (await c.get("/api/config")).json()
            assert conf["rules"]["cancel_hours"] == cfg.cancel_hours and "demo" not in conf

    asyncio.run(go())
