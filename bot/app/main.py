"""Точка входа. `python -m app.main` - запуск, `python -m app.main --check` - сухая проверка без токена и сети."""
from __future__ import annotations

import asyncio
import logging
import sys
import tempfile

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand

from .config import Config, load_config
from .db import Repo
from .handlers import admin, client, demo, trial
from .seed import seed_if_empty

log = logging.getLogger("pilates")
ROUTERS = (demo.router, admin.router, trial.router, client.router)


def build_dispatcher(cfg: Config, repo: Repo) -> Dispatcher:
    for r in ROUTERS:
        r._parent_router = None  # модульные роутеры: позволяем собрать диспетчер повторно (тесты, --check)
    dp = Dispatcher(storage=MemoryStorage())
    dp["cfg"] = cfg
    dp["repo"] = repo
    # порядок важен: демо, тренер и анкета пробного раньше общего клиентского fallback
    dp.include_routers(*ROUTERS)
    return dp


async def set_commands(bot: Bot, cfg: Config) -> None:
    cmds = [BotCommand(command="start", description="Главное меню"),
            BotCommand(command="schedule", description="Расписание и свободные места"),
            BotCommand(command="trial", description="Пробное занятие"),
            BotCommand(command="my", description="Мои записи"),
            BotCommand(command="find", description="Как нас найти")]
    if cfg.demo_mode:
        cmds += [BotCommand(command="demo", description="Демо-команды"),
                 BotCommand(command="demo_admin", description="Режим тренера вкл/выкл"),
                 BotCommand(command="today", description="Тренер: кто придёт")]
    await bot.set_my_commands(cmds)


def check() -> int:
    """Импорт модулей, конфиг, БД во временной папке, сид, свободные места, сборка диспетчера и API."""
    from .api import build_app

    cfg = load_config()
    with tempfile.TemporaryDirectory() as tmp:
        repo = Repo(cfg, f"{tmp}/check.db")
        n = seed_if_empty(repo)
        build_dispatcher(cfg, repo)
        build_app(cfg, repo)
        week = [s for s in cfg.sessions_between(cfg.now().date(), 7) if s.start > cfg.now()]
        free = sum(repo.seats_left(s) for s in week)
        print(f"OK: groups={len(cfg.groups)} sessions_7d={len(week)} free_seats_7d={free} seeded={n} "
              f"memberships={sorted(cfg.memberships)} cancel_h={cfg.cancel_hours} remind_h={cfg.reminder_hours} "
              f"hold_min={cfg.hold_minutes} api_port={cfg.api_port} demo_mode={cfg.demo_mode} "
              f"token={'set' if cfg.token else 'missing'}")
    return 0


async def run() -> None:
    from .api import start_api
    from .scheduler import loop

    cfg = load_config()
    if not cfg.token:
        sys.exit("BOT_TOKEN не задан. Скопируйте .env.example в .env и вставьте токен от @BotFather.")
    repo = Repo(cfg)
    if cfg.demo_mode:
        log.info("demo seed: %s bookings", seed_if_empty(repo))
    bot = Bot(cfg.token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = build_dispatcher(cfg, repo)
    await set_commands(bot, cfg)
    runner = await start_api(cfg, repo)
    log.info("api on :%s", cfg.api_port)
    task = asyncio.create_task(loop(bot, cfg, repo))
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        task.cancel()
        await runner.cleanup()
        await bot.session.close()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if "--check" in sys.argv:
        sys.exit(check())
    asyncio.run(run())


if __name__ == "__main__":
    main()
