"""HTTP API рядом с ботом (порт 8825): здоровье и живое расписание с местами - для сайта или мониторинга.

GET /health                 -> {"ok": true}
GET /api/schedule?days=7    -> занятия с группой, лимитом и свободными местами
GET /api/config             -> публичная часть config.json (группы, расписание, цены, правила)
"""
from __future__ import annotations

from aiohttp import web

from .config import Config
from .db import Repo

CORS = {"Access-Control-Allow-Origin": "*"}


def build_app(cfg: Config, repo: Repo) -> web.Application:
    async def health(_: web.Request) -> web.Response:
        return web.json_response({"ok": True, "studio": cfg.studio["name"]})

    async def schedule(req: web.Request) -> web.Response:
        try:
            days = max(1, min(int(req.query.get("days", "7")), cfg.booking_days))
        except ValueError:
            return web.json_response({"error": "days must be int"}, status=400)
        now = cfg.now()
        out = []
        for s in cfg.sessions_between(now.date(), days):
            if s.start <= now:
                continue
            g = cfg.groups[s.group_id]
            out.append({"start": s.start.isoformat(timespec="minutes"), "group": g.id, "name": g.name,
                        "seats": g.seats, "left": repo.seats_left(s), "waitlist": len(repo.queue(s))})
        return web.json_response({"sessions": out}, headers=CORS)

    async def config(_: web.Request) -> web.Response:
        pub = {k: cfg.raw[k] for k in ("studio", "groups", "schedule", "prices", "rules") if k in cfg.raw}
        return web.json_response(pub, headers=CORS)

    app = web.Application()
    app.add_routes([web.get("/health", health), web.get("/api/schedule", schedule), web.get("/api/config", config)])
    return app


async def start_api(cfg: Config, repo: Repo, host: str = "0.0.0.0") -> web.AppRunner:
    runner = web.AppRunner(build_app(cfg, repo))
    await runner.setup()
    await web.TCPSite(runner, host, cfg.api_port).start()
    return runner
