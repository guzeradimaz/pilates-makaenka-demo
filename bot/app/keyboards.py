"""Инлайн-клавиатуры. callback_data короткие: m:* меню, s:/b:/w: занятие, c:/cy: отмена, wo: лист ожидания, tr:* пробное, a:* тренер."""
from __future__ import annotations

from datetime import date, timedelta
from urllib.parse import quote

from aiogram.types import InlineKeyboardButton as Btn
from aiogram.types import InlineKeyboardMarkup as Kb
from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

from . import texts
from .config import Config, Session
from .db import Repo

WEEK = 7


def kb(*rows: list[Btn]) -> Kb:
    return Kb(inline_keyboard=[list(r) for r in rows])


def b(text: str, data: str) -> Btn:
    return Btn(text=text, callback_data=data)


BACK = [b("← В меню", "m:menu")]


def menu() -> Kb:
    return kb([b("🗓 Расписание и запись", "m:sched:0")],
              [b("✨ Пробное занятие", "m:trial")],
              [b("🎫 Мой абонемент", "m:sub"), b("📋 Мои записи", "m:my")],
              [b("📍 Как нас найти", "m:find"), b("💳 Цены", "m:prices")])


def schedule(cfg: Config, repo: Repo, start: date, page: int, prefix: str = "s") -> Kb:
    """Неделя занятий кнопками: «Вт 08.12 19:00 Мат · 2 места»."""
    rows = []
    now = cfg.now()
    for s in cfg.sessions_between(start, WEEK):
        if s.start <= now:
            continue
        if prefix == "tr:s" and not cfg.groups[s.group_id].trial:
            continue
        left = repo.seats_left(s)
        g = cfg.groups[s.group_id]
        tail = f"{left} {texts.plural(left, 'место', 'места', 'мест')}" if left else "мест нет 🕊"
        rows.append([b(f"{texts.day_short(s.start.date())} {s.start:%H:%M} {g.short} · {tail}", f"{prefix}:{s.sid}")])
    nav = []
    if page > 0:
        nav.append(b("← Неделя", f"m:sched:{page - 1}" if prefix == "s" else f"tr:w:{page - 1}"))
    if (page + 1) * WEEK < cfg.booking_days:
        nav.append(b("Неделя →", f"m:sched:{page + 1}" if prefix == "s" else f"tr:w:{page + 1}"))
    if nav:
        rows.append(nav)
    rows.append(BACK)
    return kb(*rows)


def session(cfg: Config, repo: Repo, s: Session, uid: int) -> Kb:
    mine = repo.user_booking_for(uid, s)
    rows = []
    if mine:
        rows.append([b("✖ Отменить запись", f"c:{mine.id}")])
    elif repo.seats_left(s):
        rows.append([b("✅ Записаться", f"b:{s.sid}")])
    else:
        rows.append([b("🕊 Сообщить, если освободится", f"w:{s.sid}")])
    rows.append([b("← К расписанию", "m:sched:0")])
    return kb(*rows)


def after_book(bid: int) -> Kb:
    return kb([b("📍 Как нас найти", "m:find"), b("📋 Мои записи", "m:my")], [b("✖ Отменить", f"c:{bid}")], BACK)


def my(repo: Repo, uid: int) -> Kb:
    rows = [[b(f"✖ Отменить {texts.day_short(x.start.date())} {x.start:%H:%M}", f"c:{x.id}")] for x in repo.upcoming(uid)]
    rows += [[b(f"Выйти из очереди {texts.day_short(w.start.date())} {w.start:%H:%M}", f"wo:{w.id}:n")] for w in repo.user_waits(uid)]
    rows.append([b("🗓 Записаться", "m:sched:0")])
    rows.append(BACK)
    return kb(*rows)


def cancel_confirm(bid: int) -> Kb:
    return kb([b("Да, отменить", f"cy:{bid}")], [b("← Оставить запись", "m:my")])


def offer(wid: int) -> Kb:
    return kb([b("✅ Беру место", f"wo:{wid}:y")], [b("Не смогу", f"wo:{wid}:n")])


def reminder(bid: int) -> Kb:
    return kb([b("👍 Буду", f"r:{bid}")], [b("📍 Как найти", "m:find"), b("✖ Отменить", f"c:{bid}")])


def renew() -> Kb:
    return kb([b("🎫 Продлить абонемент", "m:renew")], [b("🗓 Записаться", "m:sched:0")])


def sub(has: bool) -> Kb:
    return kb([b("🎫 Продлить", "m:renew")] if has else [b("✨ Пробное занятие", "m:trial")], [b("🗓 Записаться", "m:sched:0")], BACK)


def map_url(cfg: Config) -> str:
    m = cfg.studio["map"]
    return f"https://yandex.by/maps/?pt={m['lon']},{m['lat']}&z=17&l=map"


def find(cfg: Config) -> Kb:
    st = cfg.studio
    g = f"https://www.google.com/maps/search/?api=1&query={quote(st['city'] + ', ' + st['address'].split(',')[0])}"
    return kb([Btn(text="🗺 Яндекс Карты", url=map_url(cfg)), Btn(text="Google Maps", url=g)],
              [Btn(text="📷 Instagram", url=f"https://instagram.com/{st['instagram']}")],
              BACK)


def back() -> Kb:
    return kb(BACK)


# ---------- пробное ----------

def trial_exp(cfg: Config) -> Kb:
    return kb(*[[b(t, f"tr:e:{i}")] for i, t in enumerate(cfg.trial_form["experience"])], BACK)


def trial_note() -> Kb:
    return kb([b("Нет, всё в порядке", "tr:n:0")])


def trial_goal(cfg: Config) -> Kb:
    return kb(*[[b(t, f"tr:g:{i}")] for i, t in enumerate(cfg.trial_form["goals"])])


def contact() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="📱 Поделиться контактом", request_contact=True)]],
                               resize_keyboard=True, one_time_keyboard=True)


# ---------- тренер ----------

def admin_menu() -> Kb:
    return kb([b("📅 Сегодня", "a:d:0")], [b("💳 Отметить оплату абонемента", "a:pay")])


def today(cfg: Config, repo: Repo, d: date) -> Kb:
    rows = []
    for s in cfg.sessions_on(d):
        for x in repo.session_bookings(s, ("active",)):
            name = repo.user_name(x.user_id)
            rows.append([b(f"✅ {s.start:%H:%M} {name}", f"a:at:{x.id}"), b("❌", f"a:no:{x.id}")])
    off = (d - cfg.now().date()).days
    rows.append([b("◀", f"a:d:{off - 1}"), b("Сегодня", "a:d:0"), b("▶", f"a:d:{off + 1}")])
    rows.append([b("💳 Отметить оплату", "a:pay")])
    return kb(*rows)


def pay_clients(repo: Repo) -> Kb:
    rows = [[b(repo.user_name(r["id"]), f"a:pu:{r['id']}")] for r in repo.clients(12)]
    rows.append([b("← Сегодня", "a:d:0")])
    return kb(*rows)


def pay_sizes(cfg: Config, uid: int) -> Kb:
    return kb([b(f"{m.classes} - {m.price:g} {cfg.currency}", f"a:pn:{uid}:{m.classes}") for m in cfg.memberships.values()],
              [b("← Назад", "a:pay")])


def day_offset(cfg: Config, off: int) -> date:
    return cfg.now().date() + timedelta(days=off)
