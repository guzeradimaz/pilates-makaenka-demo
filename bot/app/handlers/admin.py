"""Тренер: /today (кто придёт в каждую группу, «пришёл», заканчивающиеся абонементы), отметка оплаты абонемента."""
from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from .. import keyboards as kb
from .. import studio, texts
from ..config import Config
from ..db import Repo
from ..notify import deliver

router = Router(name="admin")


def _ok(repo: Repo, uid: int) -> bool:
    return repo.is_admin(uid)


async def send_day(msg: Message, cfg: Config, repo: Repo, off: int = 0) -> None:
    d = kb.day_offset(cfg, off)
    await msg.answer(texts.today(cfg, repo, d), reply_markup=kb.today(cfg, repo, d))


@router.message(Command("admin"))
async def cmd_admin(message: Message, cfg: Config, repo: Repo) -> None:
    if not _ok(repo, message.from_user.id):
        await message.answer("Это меню для тренера.")
        return
    await message.answer(texts.admin_hello(cfg), reply_markup=kb.admin_menu())


@router.message(Command("today"))
async def cmd_today(message: Message, cfg: Config, repo: Repo) -> None:
    if not _ok(repo, message.from_user.id):
        await message.answer("Это меню для тренера.")
        return
    await send_day(message, cfg, repo, 0)


@router.callback_query(F.data.startswith("a:"))
async def admin_cb(cb: CallbackQuery, bot: Bot, cfg: Config, repo: Repo) -> None:
    if not _ok(repo, cb.from_user.id):
        await cb.answer("Только для тренера", show_alert=True)
        return
    parts = cb.data.split(":")
    act = parts[1]
    if act == "d":
        await send_day(cb.message, cfg, repo, int(parts[2]))
    elif act in ("at", "no"):
        b, events = studio.attend(cfg, repo, int(parts[2]), came=act == "at")
        if not b:
            await cb.answer("Запись не найдена", show_alert=True)
            return
        await deliver(bot, cfg, repo, events, skip=cb.from_user.id)
        name = repo.user_name(b.user_id)
        sub = repo.get_membership(b.membership_id) if b.membership_id else None
        tail = f" · ост. {sub.left}" if sub else ""
        await cb.answer(f"{name}: {'пришла' if act == 'at' else 'не пришла'}{tail}")
        await send_day(cb.message, cfg, repo, (b.start.date() - cfg.now().date()).days)
        return
    elif act == "pay":
        await cb.message.answer(texts.pay_pick_client(), reply_markup=kb.pay_clients(repo))
    elif act == "pu":
        uid = int(parts[2])
        await cb.message.answer(texts.pay_pick_size(repo, uid), reply_markup=kb.pay_sizes(cfg, uid))
    elif act == "pn":
        uid, n = int(parts[2]), int(parts[3])
        if n not in cfg.memberships:
            await cb.answer("Нет такого абонемента", show_alert=True)
            return
        sub, events = studio.pay(cfg, repo, uid, n)
        await cb.message.answer(texts.paid(cfg, repo, sub), reply_markup=kb.admin_menu())
        await deliver(bot, cfg, repo, events)
    await cb.answer()
