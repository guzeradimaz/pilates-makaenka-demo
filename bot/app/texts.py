"""Тексты бота. HTML-разметка Telegram. Коротко: 1-3 строки на сообщение."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from html import escape

from .config import Config, Session
from .db import Booking, Repo, Sub

WD = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
WD_FULL = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]
MON = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]


def plural(n: int, one: str, few: str, many: str) -> str:
    n10, n100 = n % 10, n % 100
    if n10 == 1 and n100 != 11:
        return one
    if 2 <= n10 <= 4 and not 12 <= n100 <= 14:
        return few
    return many


def seats(n: int) -> str:
    return f"{n} {plural(n, 'место', 'места', 'мест')}"


def classes(n: int) -> str:
    return f"{n} {plural(n, 'занятие', 'занятия', 'занятий')}"


def day_short(d: date) -> str:
    return f"{WD[d.weekday()]} {d.day:02d}.{d.month:02d}"


def day_full(d: date) -> str:
    return f"{WD_FULL[d.weekday()]}, {d.day} {MON[d.month - 1]}"


def when(dt: datetime) -> str:
    return f"{day_full(dt.date())}, {dt:%H:%M}"


def sess(cfg: Config, s: Session) -> str:
    return f"{day_short(s.start.date())} {s.start:%H:%M} · {cfg.groups[s.group_id].name}"


def seats_line(cfg: Config, repo: Repo, s: Session) -> str:
    left = repo.seats_left(s)
    return f"осталось {seats(left)}" if left else "мест нет"


def money(cfg: Config, v) -> str:
    return f"{v:g} {cfg.currency}"


# ---------- клиент ----------

def welcome(cfg: Config) -> str:
    st = cfg.studio
    return (f"<b>{escape(st['name'])}</b>\n"
            f"Маленькие группы до {max(g.seats for g in cfg.groups.values())} человек, тренер {escape(st['trainer'])}.\n"
            f"📍 {escape(st['address'])}, {escape(st['floor_hint'].split(',')[0])}")


def schedule(cfg: Config, start: date, days: int) -> str:
    return (f"<b>Расписание</b> · {day_short(start)} - {day_short(start + timedelta(days=days - 1))}\n"
            "Нажмите на занятие, чтобы записаться.")


def session_card(cfg: Config, repo: Repo, s: Session, uid: int) -> str:
    g = cfg.groups[s.group_id]
    left = repo.seats_left(s)
    mine = repo.user_booking_for(uid, s)
    lines = [f"<b>{escape(g.name)}</b>", f"🗓 {when(s.start)} · {g.duration} мин",
             f"👥 {escape(g.desc)} · " + (f"<b>осталось {seats(left)}</b>" if left else "<b>мест нет</b>")]
    if mine:
        lines.append("✅ Вы уже записаны")
    elif not left:
        lines.append("Можно встать в лист ожидания - сообщим, если место освободится.")
    sub = repo.active_membership(uid)
    if not mine and left:
        lines.append(f"🎫 По абонементу, осталось {classes(sub.left)}" if sub else
                     f"💳 Разовое: {money(cfg, cfg.prices['personal'] if s.group_id == 'personal' else cfg.prices['single'])}, оплата на месте")
    return "\n".join(lines)


def booked(cfg: Config, repo: Repo, b: Booking) -> str:
    g = cfg.groups[b.group_id]
    tail = {
        "membership": "🎫 Занятие спишется с абонемента после посещения.",
        "single": "💳 Оплата на месте. Абонемент выгоднее - спросите у тренера.",
        "trial": f"✨ Пробное: {money(cfg, cfg.prices['trial'])}, оплата на месте.",
    }[b.kind]
    return (f"✅ <b>Вы записаны</b>\n{g.name} · {when(b.start)}\n{tail}\n"
            f"Напомним за {cfg.reminder_hours} ч. Отмена - не позже чем за {cfg.cancel_hours} ч.")


def full(cfg: Config, s: Session) -> str:
    return f"Места на {sess(cfg, s)} закончились 😔\nВстаньте в лист ожидания - напишем, если освободится."


def waiting(cfg: Config, s: Session, pos: int) -> str:
    return (f"🕊 <b>Вы в листе ожидания</b> · {pos}-я в очереди\n{sess(cfg, s)}\n"
            f"Освободится место - напишем. Держим его {cfg.hold_minutes} мин.")


def offer(cfg: Config, s: Session) -> str:
    return (f"✨ <b>Освободилось место!</b>\n{sess(cfg, s)}\n"
            f"Держим для вас {cfg.hold_minutes} мин, потом предложим следующей в очереди.")


def offer_gone(cfg: Config, s: Session) -> str:
    return f"Место на {sess(cfg, s)} ушло следующей в очереди. Если освободится ещё - напишем."


def my(cfg: Config, repo: Repo, uid: int) -> str:
    items = repo.upcoming(uid)
    waits = repo.user_waits(uid)
    if not items and not waits:
        return "<b>Мои записи</b>\nПока записей нет."
    lines = ["<b>Мои записи</b>"]
    for b in items:
        lines.append(f"🗓 {sess(cfg, b.session)}" + (" · пробное" if b.kind == "trial" else ""))
    for w in waits:
        lines.append(f"🕊 лист ожидания: {sess(cfg, w.session)}")
    lines.append(f"Отмена без списания - не позже чем за {cfg.cancel_hours} ч.")
    return "\n".join(lines)


def cancel_ask(cfg: Config, b: Booking, late: bool) -> str:
    if late and b.kind != "trial":
        return (f"До занятия меньше {cfg.cancel_hours} ч.\n<b>Занятие спишется с абонемента</b> (или оплачивается как разовое).\n"
                "Всё равно отменить?")
    return f"Отменить запись?\n{sess(cfg, b.session)}"


def cancelled(cfg: Config, late: bool) -> str:
    return ("Запись отменена. Занятие списано по правилу отмены." if late
            else "Запись отменена, место ушло следующему в очереди. Ждём в другой день 🙌")


def reminder(cfg: Config, b: Booking) -> str:
    st = cfg.studio
    return (f"⏰ <b>Через {cfg.reminder_hours} ч занятие</b>\n{cfg.groups[b.group_id].name} · {b.start:%H:%M}\n"
            f"📍 {escape(st['address'])}, 3 этаж")


def sub_card(cfg: Config, repo: Repo, uid: int) -> str:
    sub = repo.active_membership(uid) or repo.last_membership(uid)
    if not sub:
        lines = ["<b>Абонемента пока нет</b>", "Оплата у тренера, на занятии. Бот сам будет считать остаток."]
        lines += [f"• {classes(m.classes)} - {money(cfg, m.price)}, {m.valid_days} дней" for m in cfg.memberships.values()]
        return "\n".join(lines)
    bar = "●" * (sub.total - sub.left) + "○" * sub.left
    state = "закончился" if sub.left <= 0 else f"до {sub.expires:%d.%m}"
    return (f"🎫 <b>Абонемент на {classes(sub.total)}</b>\n<b>Осталось {classes(sub.left)}</b> · {state}\n{bar}")


def renew(cfg: Config, left: int) -> str:
    return f"🎫 По абонементу <b>осталось {classes(left)}</b>.\nПродлить? Тренер отметит оплату на занятии."


def sub_over(cfg: Config) -> str:
    return "🎫 Абонемент закончился. Продлить? Тренер отметит оплату на занятии."


def sub_paid(cfg: Config, sub: Sub) -> str:
    return f"🎫 <b>Абонемент на {classes(sub.total)} активен</b>\nДо {sub.expires:%d.%m}. Остаток видно в «Мой абонемент»."


def visit(cfg: Config, repo: Repo, b: Booking, came: bool) -> str:
    if not came:
        return "Вас не было на занятии, оно списано по правилу отмены."
    sub = repo.get_membership(b.membership_id) if b.membership_id else None
    if sub:
        return f"Спасибо за занятие! 🌿\n🎫 <b>Осталось {classes(sub.left)}</b> из {sub.total}"
    return "Спасибо за занятие! 🌿"


def prices(cfg: Config) -> str:
    p = cfg.prices
    lines = ["<b>Цены</b> (демо)", f"• Пробное - {money(cfg, p['trial'])}", f"• Разовое - {money(cfg, p['single'])}",
             f"• Индивидуальное - {money(cfg, p['personal'])}"]
    lines += [f"• Абонемент {classes(m.classes)} - {money(cfg, m.price)}" for m in cfg.memberships.values()]
    lines.append(escape(p.get("note", "")))
    return "\n".join(lines)


def find_us(cfg: Config) -> str:
    st = cfg.studio
    steps = "\n".join(f"{i}. <b>{escape(s['title'])}</b> - {escape(s['text'])}" for i, s in enumerate(st["how_to_find"], 1))
    return (f"📍 <b>{escape(st['city'])}, {escape(st['address'])}</b>\n{steps}\n"
            f"⚠️ {escape(st['map_warning'])}\n📞 {escape(st['phone'])} (Viber)")


def photos_placeholder(cfg: Config) -> str:
    return "📷 " + " · ".join(escape(s["photo"]) for s in cfg.studio["how_to_find"]) + " - добавим фото студии."


# ---------- пробное ----------

def trial_intro(cfg: Config) -> str:
    return (f"✨ <b>Пробное занятие</b> · {money(cfg, cfg.prices['trial'])}\n3 коротких вопроса, чтобы {escape(cfg.studio['trainer'])} "
            "подготовилась.\n<b>1/3. Был ли опыт пилатеса?</b>")


TRIAL_NOTE = ("<b>2/3. Есть ли что-то, о чём тренеру важно знать?</b>\n"
              "Напишите одним сообщением. Увидит только тренер.")
TRIAL_GOAL = "<b>3/3. Какая цель?</b>"


def trial_pick(cfg: Config) -> str:
    return "Спасибо! Выберите занятие для пробного 👇"


def trial_done(cfg: Config, b: Booking) -> str:
    return (f"✅ <b>Вы записаны на пробное</b>\n{cfg.groups[b.group_id].name} · {when(b.start)}\n"
            f"Оплата на месте, {money(cfg, cfg.prices['trial'])}. Удобная одежда, носки.\nКак нас найти 👇")


# ---------- тренер ----------

def admin_hello(cfg: Config) -> str:
    return f"🛠 <b>Для тренера</b> · {escape(cfg.studio['short'])}\nКто придёт, отметки «пришёл», абонементы."


def kind_label(repo: Repo, b: Booking) -> str:
    if b.kind == "trial":
        return "✨ пробное"
    sub = repo.active_membership(b.user_id)
    if sub:
        return f"🎫 ост. {sub.left}"
    return "💳 разовое"


STATUS_ICON = {"active": "", "attended": " ✅", "noshow": " ❌"}


def today(cfg: Config, repo: Repo, d: date) -> str:
    sessions = cfg.sessions_on(d)
    if not sessions:
        return f"📅 <b>{day_full(d).capitalize()}</b>\nЗанятий нет."
    lines = [f"📅 <b>{day_full(d).capitalize()}</b>"]
    for s in sessions:
        g = cfg.groups[s.group_id]
        bs = repo.session_bookings(s)
        lines.append(f"\n<b>{s.start:%H:%M} {escape(g.short)}</b> · {len(bs)}/{g.seats}")
        for b in bs:
            lines.append(f"• {escape(repo.user_name(b.user_id))} - {kind_label(repo, b)}{STATUS_ICON.get(b.status, '')}")
        q = repo.queue(s)
        if q:
            lines.append(f"  🕊 в листе ожидания: {len(q)}")
    ending = repo.ending_memberships(cfg.renew_warn_left)
    if ending:
        lines.append("\n<b>Заканчиваются абонементы</b>")
        lines += [f"• {escape(repo.user_name(m.user_id))} - ост. {m.left}, до {m.expires:%d.%m}" for m in ending]
    return "\n".join(lines)


def admin_booking(cfg: Config, repo: Repo, b: Booking, title: str) -> str:
    left = repo.seats_left(b.session)
    return (f"{title}\n<b>{escape(repo.user_name(b.user_id))}</b> · {kind_label(repo, b)}\n{sess(cfg, b.session)}\n"
            f"Свободно: {seats(left)}")


def admin_trial(cfg: Config, repo: Repo, b: Booking) -> str:
    t = repo.get_trial(b.user_id)
    form = ""
    if t:
        form = (f"\nОпыт: {escape(t['experience'] or '-')}\nВажно знать: {escape(t['note'] or 'нет')}\n"
                f"Цель: {escape(t['goal'] or '-')}")
    return f"✨ <b>Пробное</b>: {escape(repo.user_name(b.user_id))}\n{sess(cfg, b.session)}{form}"


def admin_cancel(cfg: Config, repo: Repo, b: Booking, late: bool) -> str:
    q = repo.queue(b.session)
    tail = f"\nМесто предложено листу ожидания ({len(q)})." if q else ""
    return (f"✖ Отмена{' (поздняя, списано)' if late else ''}: {escape(repo.user_name(b.user_id))}\n"
            f"{sess(cfg, b.session)}{tail}")


def admin_renew(cfg: Config, repo: Repo, uid: int, total: int | None) -> str:
    return f"🎫 {escape(repo.user_name(uid))} хочет продлить абонемент" + (f" на {total}" if total else "") + ". Отметьте оплату."


def admin_sub_over(cfg: Config, repo: Repo, uid: int) -> str:
    return f"🎫 У {escape(repo.user_name(uid))} закончился абонемент."


def pay_pick_client() -> str:
    return "💳 <b>Отметить оплату</b>\nКто оплатил?"


def pay_pick_size(repo: Repo, uid: int) -> str:
    return f"💳 {escape(repo.user_name(uid))}: какой абонемент?"


def paid(cfg: Config, repo: Repo, sub: Sub) -> str:
    return (f"✅ {escape(repo.user_name(sub.user_id))}: абонемент на {classes(sub.total)}, "
            f"{money(cfg, sub.price)}, до {sub.expires:%d.%m}.\nКлиент получил уведомление.")
