"""Фон раз в 30 секунд: напоминание за reminder_hours до занятия и таймаут предложений из листа ожидания."""
from __future__ import annotations

import asyncio
import logging

from aiogram import Bot

from . import keyboards as kb
from . import studio, texts
from .config import Config
from .db import Repo
from .notify import deliver, safe_send
from .seed import seed_if_empty

log = logging.getLogger(__name__)


async def tick(bot: Bot, cfg: Config, repo: Repo) -> int:
    sent = 0
    for b in studio.due_reminders(cfg, repo):
        sent += await safe_send(bot, b.user_id, texts.reminder(cfg, b), kb.reminder(b.id))
    sent += await deliver(bot, cfg, repo, studio.expire_offers(cfg, repo))
    return sent


async def loop(bot: Bot, cfg: Config, repo: Repo, every: int = 30) -> None:
    n = 0
    while True:
        try:
            sent = await tick(bot, cfg, repo)
            if sent:
                log.info("scheduler sent: %s", sent)
            n += 1
            if cfg.demo_mode and n % 120 == 0:  # раз в час дозаполняем новые дни демо-клиентками
                seed_if_empty(repo)
        except Exception:  # noqa: BLE001 - цикл не должен умирать
            log.exception("scheduler tick failed")
        await asyncio.sleep(every)
