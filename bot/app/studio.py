"""Правила студии без Telegram: запись в группу с лимитом мест, отмена с дедлайном, лист ожидания с удержанием места,
абонементы со списанием за посещение. Функции меняют БД и возвращают события (Event) - кому и что сообщить."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta

from .config import Config, Session
from .db import Booking, Repo, Sub, ts


@dataclass
class Event:
    kind: str       # offer | offer_gone | renew | sub_over | sub_paid | admin_*
    to: int         # chat id (для admin_* - 0, рассылается всем тренерам)
    data: dict = field(default_factory=dict)


@dataclass
class Result:
    status: str                       # ok | full | dup | past | unknown | late | gone | expired | none
    booking: Booking | None = None
    events: list[Event] = field(default_factory=list)


def is_late(cfg: Config, s: Session) -> bool:
    """Отмена позже чем за cancel_hours часов до начала - занятие списывается."""
    return s.start - cfg.now() < timedelta(hours=cfg.cancel_hours)


def book(cfg: Config, repo: Repo, uid: int, s: Session, trial: bool = False) -> Result:
    if not cfg.is_scheduled(s):
        return Result("unknown")
    if s.start <= cfg.now():
        return Result("past")
    if repo.user_booking_for(uid, s):
        return Result("dup")
    if repo.seats_left(s) <= 0 or _held_for_others(repo, uid, s):
        return Result("full")
    kind = "trial" if trial else ("membership" if repo.active_membership(uid) else "single")
    b = repo.add_booking(uid, s, kind)
    for w in repo.queue(s):  # сам себя убираем из листа ожидания этого занятия
        if w.user_id == uid:
            repo.set_wait(w.id, status="booked")
    ev = [Event("admin_trial" if trial else "admin_book", 0, {"booking": b.id})]
    return Result("ok", b, ev)


def _held_for_others(repo: Repo, uid: int, s: Session) -> bool:
    """Освободившееся место придержано для того, кому его предложили из листа ожидания."""
    held = [w for w in repo.queue(s) if w.status == "offered" and w.user_id != uid]
    return len(held) >= repo.seats_left(s)


def cancel(cfg: Config, repo: Repo, uid: int, bid: int) -> Result:
    b = repo.get_booking(bid)
    if not b or b.user_id != uid or b.status != "active":
        return Result("none")
    late = is_late(cfg, b.session)
    events: list[Event] = []
    if late and b.kind != "trial":
        repo.set_booking(b.id, status="late_cancel")
        events += _deduct(cfg, repo, b)
    else:
        repo.set_booking(b.id, status="cancelled")
    events.append(Event("admin_cancel", 0, {"booking": b.id, "late": late}))
    events += offer_next(cfg, repo, b.session)
    return Result("late" if late else "ok", repo.get_booking(b.id), events)


def join_wait(cfg: Config, repo: Repo, uid: int, s: Session) -> tuple[int, int]:
    """Встать в лист ожидания. Возвращает (id, место в очереди)."""
    w = repo.add_wait(uid, s)
    q = repo.queue(s)
    return w.id, [x.id for x in q].index(w.id) + 1


def offer_next(cfg: Config, repo: Repo, s: Session) -> list[Event]:
    """Свободное место -> предложение первому в очереди. Место держится hold_minutes, потом уходит следующему."""
    if s.start <= cfg.now():
        return []
    q = repo.queue(s)
    pending = sum(1 for w in q if w.status == "offered")
    free = repo.seats_left(s) - pending
    events = []
    for w in q:
        if free <= 0:
            break
        if w.status != "waiting":
            continue
        repo.set_wait(w.id, status="offered", offered_at=ts(cfg.now()))
        events.append(Event("offer", w.user_id, {"wait": w.id, "sid": s.sid}))
        free -= 1
    return events


def accept_offer(cfg: Config, repo: Repo, uid: int, wid: int) -> Result:
    w = repo.get_wait(wid)
    if not w or w.user_id != uid:
        return Result("none")
    if w.status != "offered":
        return Result("expired")
    repo.set_wait(w.id, status="booked")
    r = book(cfg, repo, uid, w.session)
    if r.status == "dup":
        return Result("dup", repo.user_booking_for(uid, w.session))
    if r.status != "ok":
        repo.set_wait(w.id, status="passed")
        return Result("gone")
    return r


def decline_offer(cfg: Config, repo: Repo, uid: int, wid: int) -> list[Event]:
    w = repo.get_wait(wid)
    if not w or w.user_id != uid or w.status not in ("offered", "waiting"):
        return []
    repo.set_wait(w.id, status="passed")
    return offer_next(cfg, repo, w.session)


def expire_offers(cfg: Config, repo: Repo) -> list[Event]:
    """Таймаут: кто не ответил за hold_minutes - место предлагается следующему."""
    events = []
    for w in repo.expired_offers(cfg.now(), cfg.hold_minutes):
        repo.set_wait(w.id, status="passed")
        events.append(Event("offer_gone", w.user_id, {"sid": w.session.sid}))
        events += offer_next(cfg, repo, w.session)
    return events


def _deduct(cfg: Config, repo: Repo, b: Booking) -> list[Event]:
    """Списать занятие с действующего абонемента. Пробное не списывается."""
    if b.kind == "trial":
        return []
    sub = repo.active_membership(b.user_id)
    if not sub:
        return []
    left = sub.left - 1
    repo.set_membership(sub.id, left=left)
    repo.set_booking(b.id, membership_id=sub.id)
    if left <= 0:
        return [Event("sub_over", b.user_id, {"sub": sub.id}), Event("admin_sub_over", 0, {"user": b.user_id, "sub": sub.id})]
    if left <= cfg.renew_warn_left:
        return [Event("renew", b.user_id, {"sub": sub.id, "left": left})]
    return []


def attend(cfg: Config, repo: Repo, bid: int, came: bool = True) -> tuple[Booking | None, list[Event]]:
    """Тренер отметил «пришёл» (или «не пришёл» - занятие тоже списывается, как поздняя отмена)."""
    b = repo.get_booking(bid)
    if not b or b.status != "active":
        return b, []
    repo.set_booking(b.id, status="attended" if came else "noshow")
    events = _deduct(cfg, repo, b)
    events.insert(0, Event("visit", b.user_id, {"booking": b.id, "came": came}))
    return repo.get_booking(b.id), events


def pay(cfg: Config, repo: Repo, uid: int, classes: int) -> tuple[Sub, list[Event]]:
    m = cfg.memberships[classes]
    now = cfg.now()
    sub = repo.add_membership(uid, m.classes, m.price, now, now + timedelta(days=m.valid_days))
    # будущие разовые записи клиента теперь идут по абонементу
    for b in repo.upcoming(uid):
        if b.kind == "single":
            repo.set_booking(b.id, kind="membership")
    return sub, [Event("sub_paid", uid, {"sub": sub.id})]


def request_renew(cfg: Config, repo: Repo, uid: int) -> list[Event]:
    sub = repo.last_membership(uid)
    if sub:
        repo.set_membership(sub.id, renew_asked=1)
    return [Event("admin_renew", 0, {"user": uid, "total": sub.total if sub else None})]


def due_reminders(cfg: Config, repo: Repo) -> list[Booking]:
    out = repo.due_reminders(cfg.now(), cfg.reminder_hours)
    for b in out:
        repo.set_booking(b.id, reminded=1)  # сначала помечаем, чтобы не задублировать при ошибке сети
    return out
