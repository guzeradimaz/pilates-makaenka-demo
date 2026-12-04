"""Доставка событий из studio.py: клиенту - его сообщение, admin_* - всем тренерам. Демо-клиенты (id < 0) пропускаются."""
from __future__ import annotations

import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from . import keyboards as kb
from . import texts
from .config import Config, Session
from .db import Repo
from .studio import Event

log = logging.getLogger(__name__)


async def safe_send(bot: Bot, chat_id: int, text: str, markup=None) -> bool:
    if chat_id <= 0:
        return False
    try:
        await bot.send_message(chat_id, text, reply_markup=markup)
        return True
    except TelegramAPIError as e:  # заблокировал бота и т.п. - не роняем цикл
        log.warning("send to %s failed: %s", chat_id, e)
        return False


def render(cfg: Config, repo: Repo, ev: Event) -> tuple[str, object] | None:
    d = ev.data
    if ev.kind == "offer":
        return texts.offer(cfg, Session.parse(d["sid"])), kb.offer(d["wait"])
    if ev.kind == "offer_gone":
        return texts.offer_gone(cfg, Session.parse(d["sid"])), kb.back()
    if ev.kind == "renew":
        return texts.renew(cfg, d["left"]), kb.renew()
    if ev.kind == "sub_over":
        return texts.sub_over(cfg), kb.renew()
    if ev.kind == "sub_paid":
        return texts.sub_paid(cfg, repo.get_membership(d["sub"])), kb.menu()
    if ev.kind == "visit":
        b = repo.get_booking(d["booking"])
        return texts.visit(cfg, repo, b, d["came"]), None
    if ev.kind == "admin_book":
        return texts.admin_booking(cfg, repo, repo.get_booking(d["booking"]), "🆕 Запись"), kb.admin_menu()
    if ev.kind == "admin_trial":
        return texts.admin_trial(cfg, repo, repo.get_booking(d["booking"])), kb.admin_menu()
    if ev.kind == "admin_cancel":
        return texts.admin_cancel(cfg, repo, repo.get_booking(d["booking"]), d["late"]), None
    if ev.kind == "admin_renew":
        return texts.admin_renew(cfg, repo, d["user"], d["total"]), kb.kb([kb.b("💳 Отметить оплату", f"a:pu:{d['user']}")])
    if ev.kind == "admin_sub_over":
        return texts.admin_sub_over(cfg, repo, d["user"]), kb.kb([kb.b("💳 Отметить оплату", f"a:pu:{d['user']}")])
    return None


async def deliver(bot: Bot, cfg: Config, repo: Repo, events: list[Event], skip: int | None = None) -> int:
    """skip - чат, которому уже ответили в текущем хендлере (тренер, который сам нажал кнопку)."""
    sent = 0
    for ev in events:
        r = render(cfg, repo, ev)
        if not r:
            continue
        text, markup = r
        targets = repo.admins() if ev.kind.startswith("admin_") else [ev.to]
        for chat in targets:
            if chat == skip and ev.kind.startswith("admin_"):
                continue
            sent += await safe_send(bot, chat, text, markup)
    return sent
