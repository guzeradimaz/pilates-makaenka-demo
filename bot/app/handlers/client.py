"""Клиент: меню, расписание с местами, запись, лист ожидания, отмена, абонемент, как найти."""
from __future__ import annotations

from datetime import timedelta

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import keyboards as kb
from .. import studio, texts
from ..config import Config, Session
from ..db import Repo
from ..notify import deliver

router = Router(name="client")


def _hello(repo: Repo, user) -> None:
    repo.ensure_user(user.id, user.username, user.first_name)


async def send_schedule(msg: Message, cfg: Config, repo: Repo, page: int = 0) -> None:
    start = cfg.now().date() + timedelta(days=page * kb.WEEK)
    await msg.answer(texts.schedule(cfg, start, kb.WEEK), reply_markup=kb.schedule(cfg, repo, start, page))


async def send_find(msg: Message, cfg: Config) -> None:
    await msg.answer(texts.find_us(cfg), reply_markup=kb.find(cfg))
    m = cfg.studio["map"]
    if m.get("verified"):
        await msg.answer_location(m["lat"], m["lon"])
    else:
        await msg.answer(texts.photos_placeholder(cfg))


@router.message(CommandStart())
async def start(message: Message, command: CommandObject, state: FSMContext, cfg: Config, repo: Repo) -> None:
    await state.clear()
    _hello(repo, message.from_user)
    arg = (command.args or "").strip()
    if arg and not repo.get_user(message.from_user.id)["source"]:
        repo.update_user(message.from_user.id, source=arg[:32])
    if arg == "trial":
        from .trial import trial_start
        await trial_start(message, state, cfg)
        return
    await message.answer(texts.welcome(cfg), reply_markup=kb.menu())
    if arg in ("book", "schedule"):
        await send_schedule(message, cfg, repo)


@router.message(Command("schedule"))
async def cmd_schedule(message: Message, cfg: Config, repo: Repo) -> None:
    _hello(repo, message.from_user)
    await send_schedule(message, cfg, repo)


@router.message(Command("my"))
async def cmd_my(message: Message, cfg: Config, repo: Repo) -> None:
    _hello(repo, message.from_user)
    await message.answer(texts.my(cfg, repo, message.from_user.id), reply_markup=kb.my(repo, message.from_user.id))


@router.message(Command("find"))
async def cmd_find(message: Message, cfg: Config) -> None:
    await send_find(message, cfg)


@router.callback_query(F.data == "m:menu")
async def cb_menu(cb: CallbackQuery, state: FSMContext, cfg: Config) -> None:
    await state.clear()
    await cb.message.answer("Чем помочь? 🌿", reply_markup=kb.menu())
    await cb.answer()


@router.callback_query(F.data.startswith("m:sched:"))
async def cb_sched(cb: CallbackQuery, cfg: Config, repo: Repo) -> None:
    _hello(repo, cb.from_user)
    page = max(0, int(cb.data.split(":")[2]))
    await send_schedule(cb.message, cfg, repo, page)
    await cb.answer()


@router.callback_query(F.data.startswith("s:"))
async def cb_session(cb: CallbackQuery, cfg: Config, repo: Repo) -> None:
    s = Session.parse(cb.data[2:])
    if not cfg.is_scheduled(s):
        await cb.answer("Такого занятия нет в расписании", show_alert=True)
        return
    await cb.message.answer(texts.session_card(cfg, repo, s, cb.from_user.id), reply_markup=kb.session(cfg, repo, s, cb.from_user.id))
    await cb.answer()


@router.callback_query(F.data.startswith("b:"))
async def cb_book(cb: CallbackQuery, bot: Bot, cfg: Config, repo: Repo) -> None:
    _hello(repo, cb.from_user)
    s = Session.parse(cb.data[2:])
    r = studio.book(cfg, repo, cb.from_user.id, s)
    if r.status == "full":
        await cb.message.answer(texts.full(cfg, s), reply_markup=kb.session(cfg, repo, s, cb.from_user.id))
    elif r.status == "dup":
        await cb.answer("Вы уже записаны на это занятие", show_alert=True)
        return
    elif r.status != "ok":
        await cb.answer("Это занятие уже недоступно", show_alert=True)
        return
    else:
        await cb.message.answer(texts.booked(cfg, repo, r.booking), reply_markup=kb.after_book(r.booking.id))
        await deliver(bot, cfg, repo, r.events)
    await cb.answer()


@router.callback_query(F.data.startswith("w:"))
async def cb_wait(cb: CallbackQuery, cfg: Config, repo: Repo) -> None:
    _hello(repo, cb.from_user)
    s = Session.parse(cb.data[2:])
    if repo.seats_left(s) > 0 and not studio._held_for_others(repo, cb.from_user.id, s):
        await cb.message.answer("Место как раз освободилось 🙌", reply_markup=kb.session(cfg, repo, s, cb.from_user.id))
    else:
        _, pos = studio.join_wait(cfg, repo, cb.from_user.id, s)
        await cb.message.answer(texts.waiting(cfg, s, pos), reply_markup=kb.kb([kb.b("📋 Мои записи", "m:my")], kb.BACK))
    await cb.answer()


@router.callback_query(F.data.startswith("wo:"))
async def cb_offer(cb: CallbackQuery, bot: Bot, cfg: Config, repo: Repo) -> None:
    _, wid, ans = cb.data.split(":")
    if ans == "y":
        r = studio.accept_offer(cfg, repo, cb.from_user.id, int(wid))
        if r.status == "ok":
            await cb.message.answer(texts.booked(cfg, repo, r.booking), reply_markup=kb.after_book(r.booking.id))
            await deliver(bot, cfg, repo, r.events)
        elif r.status == "dup":
            await cb.answer("Вы уже записаны", show_alert=True)
            return
        else:
            await cb.message.answer("Увы, место уже ушло следующей в очереди. Напишем, если освободится ещё.", reply_markup=kb.back())
    else:
        await deliver(bot, cfg, repo, studio.decline_offer(cfg, repo, cb.from_user.id, int(wid)))
        await cb.message.answer("Хорошо, место передали дальше.", reply_markup=kb.back())
    await cb.answer()


@router.callback_query(F.data.startswith("c:"))
async def cb_cancel_ask(cb: CallbackQuery, cfg: Config, repo: Repo) -> None:
    b = repo.get_booking(int(cb.data[2:]))
    if not b or b.user_id != cb.from_user.id or b.status != "active":
        await cb.answer("Запись уже неактивна", show_alert=True)
        return
    await cb.message.answer(texts.cancel_ask(cfg, b, studio.is_late(cfg, b.session)), reply_markup=kb.cancel_confirm(b.id))
    await cb.answer()


@router.callback_query(F.data.startswith("cy:"))
async def cb_cancel(cb: CallbackQuery, bot: Bot, cfg: Config, repo: Repo) -> None:
    r = studio.cancel(cfg, repo, cb.from_user.id, int(cb.data[3:]))
    if r.status == "none":
        await cb.answer("Запись уже неактивна", show_alert=True)
        return
    await cb.message.answer(texts.cancelled(cfg, r.status == "late"), reply_markup=kb.menu())
    await deliver(bot, cfg, repo, r.events)
    await cb.answer()


@router.callback_query(F.data.startswith("r:"))
async def cb_reminder_ok(cb: CallbackQuery) -> None:
    await cb.message.answer("Ждём вас! 🌿")
    await cb.answer()


@router.callback_query(F.data == "m:my")
async def cb_my(cb: CallbackQuery, cfg: Config, repo: Repo) -> None:
    await cb.message.answer(texts.my(cfg, repo, cb.from_user.id), reply_markup=kb.my(repo, cb.from_user.id))
    await cb.answer()


@router.callback_query(F.data == "m:sub")
async def cb_sub(cb: CallbackQuery, cfg: Config, repo: Repo) -> None:
    uid = cb.from_user.id
    await cb.message.answer(texts.sub_card(cfg, repo, uid), reply_markup=kb.sub(repo.last_membership(uid) is not None))
    await cb.answer()


@router.callback_query(F.data == "m:renew")
async def cb_renew(cb: CallbackQuery, bot: Bot, cfg: Config, repo: Repo) -> None:
    await deliver(bot, cfg, repo, studio.request_renew(cfg, repo, cb.from_user.id))
    await cb.message.answer(f"Передали {cfg.studio['trainer']}: она отметит оплату на ближайшем занятии.", reply_markup=kb.back())
    await cb.answer()


@router.callback_query(F.data == "m:find")
async def cb_find(cb: CallbackQuery, cfg: Config) -> None:
    await send_find(cb.message, cfg)
    await cb.answer()


@router.callback_query(F.data == "m:prices")
async def cb_prices(cb: CallbackQuery, cfg: Config) -> None:
    await cb.message.answer(texts.prices(cfg), reply_markup=kb.kb([kb.b("✨ Пробное занятие", "m:trial")], kb.BACK))
    await cb.answer()


@router.message(F.text)
async def fallback(message: Message, cfg: Config, repo: Repo) -> None:
    _hello(repo, message.from_user)
    await message.answer("Я лучше понимаю кнопки 🙂 Расписание и свободные места - здесь:", reply_markup=kb.menu())
