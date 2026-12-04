"""Демо-команды для показа владелице с одного телефона. Работают только при DEMO_MODE=1."""
from __future__ import annotations

from aiogram import Bot, Router
from aiogram.filters import Command
from aiogram.types import Message

from .. import keyboards as kb
from .. import studio, texts
from ..config import Config
from ..db import Repo
from ..notify import deliver
from ..seed import fake_ids

router = Router(name="demo")

HELP = (
    "<b>Демо-команды</b>\n"
    "/demo_admin - режим тренера вкл/выкл (обе стороны в одном чате)\n"
    "/demo_pay8 - тренер отметил абонемент на 8\n"
    "/demo_visit - отметить ближайшее занятие «пришла»\n"
    "/demo_remind - напоминание за 3 ч прямо сейчас\n"
    "/demo_cancel_other - другая клиентка отменила (место уходит из листа ожидания)\n"
    "/demo_timeout - время на ответ из листа ожидания вышло\n"
    "/demo_reset - удалить мои записи, абонементы, анкету\n"
    "/today - тренер: кто придёт"
)


async def _guard(message: Message, cfg: Config, repo: Repo) -> bool:
    if not cfg.demo_mode:
        await message.answer("Демо-команды выключены (DEMO_MODE=0).")
        return False
    repo.ensure_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
    return True


@router.message(Command("demo"))
async def demo_help(message: Message, cfg: Config, repo: Repo) -> None:
    if await _guard(message, cfg, repo):
        await message.answer(HELP)


@router.message(Command("demo_admin"))
async def demo_admin(message: Message, cfg: Config, repo: Repo) -> None:
    if not await _guard(message, cfg, repo):
        return
    new = 0 if repo.get_user(message.from_user.id)["demo_admin"] else 1
    repo.update_user(message.from_user.id, demo_admin=new)
    if new:
        await message.answer("🛠 Режим тренера включён: новые записи, отмены и анкеты будут приходить сюда же.",
                             reply_markup=kb.admin_menu())
    else:
        await message.answer("Режим тренера выключен.")


@router.message(Command("demo_pay8"))
async def demo_pay8(message: Message, bot: Bot, cfg: Config, repo: Repo) -> None:
    if not await _guard(message, cfg, repo):
        return
    n = 8 if 8 in cfg.memberships else sorted(cfg.memberships)[0]
    sub, events = studio.pay(cfg, repo, message.from_user.id, n)
    await deliver(bot, cfg, repo, events)


@router.message(Command("demo_visit"))
async def demo_visit(message: Message, bot: Bot, cfg: Config, repo: Repo) -> None:
    if not await _guard(message, cfg, repo):
        return
    up = repo.upcoming(message.from_user.id)
    if not up:
        await message.answer("Сначала запишитесь на занятие.", reply_markup=kb.menu())
        return
    _, events = studio.attend(cfg, repo, up[0].id)
    await deliver(bot, cfg, repo, events)


@router.message(Command("demo_remind"))
async def demo_remind(message: Message, cfg: Config, repo: Repo) -> None:
    if not await _guard(message, cfg, repo):
        return
    up = repo.upcoming(message.from_user.id)
    if not up:
        await message.answer("Сначала запишитесь - напоминание придёт по ближайшему занятию.", reply_markup=kb.menu())
        return
    await message.answer(texts.reminder(cfg, up[0]), reply_markup=kb.reminder(up[0].id))


@router.message(Command("demo_cancel_other"))
async def demo_cancel_other(message: Message, bot: Bot, cfg: Config, repo: Repo) -> None:
    """Демо-клиентка отменяет запись там, где вы стоите в листе ожидания (или в первой заполненной группе)."""
    if not await _guard(message, cfg, repo):
        return
    uid = message.from_user.id
    waits = repo.user_waits(uid)
    sessions = [w.session for w in waits] or [s for s in cfg.sessions_between(cfg.now().date(), cfg.booking_days)
                                               if s.start > cfg.now() and repo.seats_left(s) == 0]
    fakes = set(fake_ids(repo))
    for s in sessions:
        victim = next((b for b in repo.session_bookings(s, ("active",)) if b.user_id in fakes), None)
        if victim:
            await message.answer(f"🎭 Демо: {repo.user_name(victim.user_id)} отменила {texts.sess(cfg, s)}.")
            r = studio.cancel(cfg, repo, victim.user_id, victim.id)
            await deliver(bot, cfg, repo, r.events)
            return
    await message.answer("Нет заполненных групп с демо-клиентами. Встаньте в лист ожидания на заполненное занятие.")


@router.message(Command("demo_timeout"))
async def demo_timeout(message: Message, bot: Bot, cfg: Config, repo: Repo) -> None:
    if not await _guard(message, cfg, repo):
        return
    repo.conn.execute("UPDATE waitlist SET offered_at='2000-01-01T00:00' WHERE status='offered'")
    repo.conn.commit()
    n = await deliver(bot, cfg, repo, studio.expire_offers(cfg, repo))
    await message.answer(f"⏱ Время ответа вышло, место передано дальше (уведомлений: {n}).")


@router.message(Command("demo_reset"))
async def demo_reset(message: Message, cfg: Config, repo: Repo) -> None:
    if not await _guard(message, cfg, repo):
        return
    repo.reset_user(message.from_user.id)
    await message.answer("Сброшено: ваши записи, абонементы, лист ожидания и анкета удалены.", reply_markup=kb.menu())
