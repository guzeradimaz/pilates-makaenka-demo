"""Правила студии без Telegram: места, отмена с дедлайном, лист ожидания с таймаутом, абонемент."""
from datetime import datetime, timedelta

from app import studio
from app.config import Session
from app.seed import fake_ids

TUE19 = Session(datetime(2026, 12, 8, 19, 0), "mat")
WED19 = Session(datetime(2026, 12, 9, 19, 0), "mat")
THU19 = Session(datetime(2026, 12, 10, 19, 0), "mat")
U, U2 = 555, 556


def test_seed_matches_config(cfg, repo):
    assert repo.seats_left(TUE19) == 2          # «Вт 19:00 - осталось 2 места»
    assert repo.seats_left(THU19) == 0          # заполненная группа для листа ожидания
    assert len(repo.ending_memberships(cfg.renew_warn_left)) >= 2


def test_book_until_full(cfg, repo):
    assert studio.book(cfg, repo, U, TUE19).status == "ok"
    assert studio.book(cfg, repo, U, TUE19).status == "dup"
    assert studio.book(cfg, repo, U2, TUE19).status == "ok"
    assert repo.seats_left(TUE19) == 0
    assert studio.book(cfg, repo, 557, TUE19).status == "full"
    assert studio.book(cfg, repo, U, Session(datetime(2026, 12, 8, 19, 30), "mat")).status == "unknown"


def test_single_then_membership(cfg, repo):
    r = studio.book(cfg, repo, U, TUE19)
    assert r.booking.kind == "single"
    studio.pay(cfg, repo, U, 8)
    assert repo.get_booking(r.booking.id).kind == "membership"  # будущие разовые переходят на абонемент
    assert studio.book(cfg, repo, U, WED19).booking.kind == "membership"


def test_attend_deducts_and_warns(cfg, repo):
    studio.pay(cfg, repo, U, 4)
    kinds = []
    days = [TUE19, WED19, Session(datetime(2026, 12, 12, 11, 15), "mat"), Session(datetime(2026, 12, 14, 19, 0), "mat")]
    for s in days:
        b = studio.book(cfg, repo, U, s).booking
        _, ev = studio.attend(cfg, repo, b.id)
        kinds.append([e.kind for e in ev])
    assert repo.last_membership(U).left == 0
    assert kinds[0] == ["visit"]                       # 4 -> 3
    assert "renew" in kinds[2]                          # осталось 1 -> «продлить абонемент»
    assert "sub_over" in kinds[3] and "admin_sub_over" in kinds[3]


def test_trial_not_deducted(cfg, repo):
    studio.pay(cfg, repo, U, 8)
    b = studio.book(cfg, repo, U, TUE19, trial=True).booking
    studio.attend(cfg, repo, b.id)
    assert repo.active_membership(U).left == 8


def test_cancel_early_free_late_deducted(cfg, repo, clock):
    studio.pay(cfg, repo, U, 8)
    b = studio.book(cfg, repo, U, TUE19).booking
    assert studio.cancel(cfg, repo, U, b.id).status == "ok"
    assert repo.active_membership(U).left == 8
    b = studio.book(cfg, repo, U, TUE19).booking
    clock.now = TUE19.start - timedelta(hours=cfg.cancel_hours - 1)  # позже дедлайна
    r = studio.cancel(cfg, repo, U, b.id)
    assert r.status == "late" and repo.get_booking(b.id).status == "late_cancel"
    assert repo.active_membership(U).left == 7


def test_waitlist_offer_accept(cfg, repo):
    wid, pos = studio.join_wait(cfg, repo, U, THU19)
    assert pos == 1
    victim = next(b for b in repo.session_bookings(THU19) if b.user_id in fake_ids(repo))
    r = studio.cancel(cfg, repo, victim.user_id, victim.id)
    offers = [e for e in r.events if e.kind == "offer"]
    assert [e.to for e in offers] == [U]
    # место придержано: случайный клиент его не займёт
    assert studio.book(cfg, repo, 777, THU19).status == "full"
    acc = studio.accept_offer(cfg, repo, U, wid)
    assert acc.status == "ok" and repo.seats_left(THU19) == 0


def test_waitlist_timeout_passes_to_next(cfg, repo, clock):
    w1, _ = studio.join_wait(cfg, repo, U, THU19)
    w2, pos2 = studio.join_wait(cfg, repo, U2, THU19)
    assert pos2 == 2
    victim = next(b for b in repo.session_bookings(THU19) if b.user_id < 0)
    studio.cancel(cfg, repo, victim.user_id, victim.id)
    clock.now = clock.now + timedelta(minutes=cfg.hold_minutes + 1)
    ev = studio.expire_offers(cfg, repo)
    assert [(e.kind, e.to) for e in ev] == [("offer_gone", U), ("offer", U2)]
    assert studio.accept_offer(cfg, repo, U, w1).status == "expired"
    assert studio.accept_offer(cfg, repo, U2, w2).status == "ok"


def test_decline_passes_to_next(cfg, repo):
    w1, _ = studio.join_wait(cfg, repo, U, THU19)
    studio.join_wait(cfg, repo, U2, THU19)
    victim = next(b for b in repo.session_bookings(THU19) if b.user_id < 0)
    studio.cancel(cfg, repo, victim.user_id, victim.id)
    ev = studio.decline_offer(cfg, repo, U, w1)
    assert [(e.kind, e.to) for e in ev] == [("offer", U2)]


def test_reminder_window(cfg, repo, clock):
    b = studio.book(cfg, repo, U, TUE19).booking
    assert studio.due_reminders(cfg, repo) == []
    clock.now = TUE19.start - timedelta(hours=cfg.reminder_hours)
    assert [x.id for x in studio.due_reminders(cfg, repo)] == [b.id]
    assert studio.due_reminders(cfg, repo) == []  # не дублируется
