"""Пробное занятие: 3 вопроса (опыт, что важно знать тренеру, цель) -> выбор занятия -> запись -> как нас найти."""
from __future__ import annotations

from datetime import timedelta

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import keyboards as kb
from .. import studio, texts
from ..config import Config, Session
from ..db import Repo
from ..notify import deliver
from ..states import Trial
from .client import send_find

router = Router(name="trial")


async def trial_start(message: Message, state: FSMContext, cfg: Config) -> None:
    await state.clear()
    await state.set_state(Trial.exp)
    await message.answer(texts.trial_intro(cfg), reply_markup=kb.trial_exp(cfg))


@router.message(Command("trial"))
async def cmd_trial(message: Message, state: FSMContext, cfg: Config, repo: Repo) -> None:
    repo.ensure_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
    await trial_start(message, state, cfg)


@router.callback_query(F.data == "m:trial")
async def cb_trial(cb: CallbackQuery, state: FSMContext, cfg: Config, repo: Repo) -> None:
    repo.ensure_user(cb.from_user.id, cb.from_user.username, cb.from_user.first_name)
    await trial_start(cb.message, state, cfg)
    await cb.answer()


@router.callback_query(F.data.startswith("tr:e:"))
async def cb_exp(cb: CallbackQuery, state: FSMContext, cfg: Config) -> None:
    opts = cfg.trial_form["experience"]
    await state.update_data(exp=opts[int(cb.data[5:]) % len(opts)])
    await state.set_state(Trial.note)
    await cb.message.answer(texts.TRIAL_NOTE, reply_markup=kb.trial_note())
    await cb.answer()


async def _ask_goal(msg: Message, state: FSMContext, cfg: Config) -> None:
    await state.set_state(Trial.goal)
    await msg.answer(texts.TRIAL_GOAL, reply_markup=kb.trial_goal(cfg))


@router.message(Trial.note, F.text)
async def note_text(message: Message, state: FSMContext, cfg: Config) -> None:
    await state.update_data(note=message.text.strip()[:500])
    await _ask_goal(message, state, cfg)


@router.callback_query(F.data == "tr:n:0")
async def note_none(cb: CallbackQuery, state: FSMContext, cfg: Config) -> None:
    await state.update_data(note="")
    await _ask_goal(cb.message, state, cfg)
    await cb.answer()


@router.callback_query(F.data.startswith("tr:g:"))
async def cb_goal(cb: CallbackQuery, state: FSMContext, cfg: Config, repo: Repo) -> None:
    opts = cfg.trial_form["goals"]
    data = await state.update_data(goal=opts[int(cb.data[5:]) % len(opts)])
    repo.save_trial(cb.from_user.id, data.get("exp", ""), data.get("note", ""), data["goal"])
    await state.set_state(Trial.pick)
    start = cfg.now().date()
    await cb.message.answer(texts.trial_pick(cfg), reply_markup=kb.schedule(cfg, repo, start, 0, prefix="tr:s"))
    await cb.answer()


@router.callback_query(F.data.startswith("tr:w:"))
async def cb_week(cb: CallbackQuery, cfg: Config, repo: Repo) -> None:
    page = max(0, int(cb.data[5:]))
    start = cfg.now().date() + timedelta(days=page * kb.WEEK)
    await cb.message.answer(texts.trial_pick(cfg), reply_markup=kb.schedule(cfg, repo, start, page, prefix="tr:s"))
    await cb.answer()


@router.callback_query(F.data.startswith("tr:s:"))
async def cb_pick(cb: CallbackQuery, bot: Bot, state: FSMContext, cfg: Config, repo: Repo) -> None:
    s = Session.parse(cb.data[5:])
    r = studio.book(cfg, repo, cb.from_user.id, s, trial=True)
    if r.status == "full":
        await cb.message.answer(texts.full(cfg, s), reply_markup=kb.session(cfg, repo, s, cb.from_user.id))
        await cb.answer()
        return
    if r.status != "ok":
        await cb.answer("Это занятие недоступно, выберите другое", show_alert=True)
        return
    await state.clear()
    await cb.message.answer(texts.trial_done(cfg, r.booking), reply_markup=kb.after_book(r.booking.id))
    await send_find(cb.message, cfg)
    await deliver(bot, cfg, repo, r.events)
    await cb.answer()
